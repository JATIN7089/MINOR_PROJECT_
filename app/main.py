"""FastAPI entry point for the PDF RAG application."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import Settings
from .auth import create_auth_router
from .help import help_reply
from .rag import RAGService


settings = Settings.from_env()
rag_service = RAGService(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title="PDF RAG Studio",
    description="Upload PDFs and ask questions with local retrieval and optional LLM generation.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")
app.include_router(create_auth_router(settings.data_dir))


Language = Literal["auto", "en", "hi", "hinglish", "bn", "ta", "te", "mr", "ur", "es", "fr", "de", "pt", "ar", "zh", "ja"]


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    top_k: int | None = Field(default=None, ge=1, le=10)
    language: Language = "auto"


class HelpRequest(BaseModel):
    topic: Literal["welcome", "github", "drive", "upload", "error", "chat", "support", "other", "secret"]
    language: Language = "auto"


@app.post("/api/help/reply")
async def pip_reply(request: HelpRequest) -> dict:
    return await help_reply(settings, request.topic, request.language)


@app.get("/")
async def index() -> FileResponse:
    frontend = static_dir / "frontend" / "index.html"
    return FileResponse(frontend if frontend.is_file() else static_dir / "index.html")


@app.get("/login")
async def login_page() -> FileResponse:
    return FileResponse(static_dir / "auth.html")


@app.get("/api/health")
async def health() -> dict:
    return await rag_service.health_status()


@app.get("/api/documents")
async def list_documents() -> dict:
    return {"documents": rag_service.list_documents()}


@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)) -> dict:
    content = await file.read()
    try:
        document = rag_service.add_pdf(file.filename or "document.pdf", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"document": document.__dict__}


@app.get("/api/documents/{doc_id}/file")
async def preview_document(doc_id: str) -> FileResponse:
    path = rag_service.document_path(doc_id)
    if not path:
        raise HTTPException(status_code=404, detail="Document not found")
    return FileResponse(path, media_type="application/pdf", headers={"Content-Disposition": "inline"})


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str) -> dict:
    if not rag_service.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="Document not found")
    return {"status": "deleted"}


@app.post("/api/chat")
async def chat(request: ChatRequest) -> dict:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    return await rag_service.answer(question, request.top_k, request.language)

# Credentials are request-scoped: never written to disk or returned to clients.
import base64
import httpx
from urllib.parse import quote
from fastapi.concurrency import run_in_threadpool

class ConnectorRequest(BaseModel):
    provider: str
    token: str = Field(min_length=1, max_length=4096)
    repository: str = Field(default="", max_length=200)
    path: str = Field(default="", max_length=1000)
    file_id: str = Field(default="", max_length=300)

async def connector_fetch(request: ConnectorRequest, importing: bool = False):
    if request.provider not in {"github", "drive"}:
        raise HTTPException(400, "Unsupported provider")
    async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
        headers = {"Authorization": f"Bearer {request.token}"}
        if request.provider == "github":
            parts = request.repository.strip().split("/")
            if len(parts) != 2 or not all(__import__('re').fullmatch(r'[A-Za-z0-9_.-]+', p) and p not in {'.','..'} for p in parts):
                raise HTTPException(400, "Enter repository as owner/repository")
            path = request.path.strip('/')
            if any(p in {'.','..'} for p in path.split('/')):
                raise HTTPException(400, "Invalid path")
            url = f"https://api.github.com/repos/{request.repository}/contents/{quote(path, safe='/')}"
            headers['Accept'] = 'application/vnd.github+json'
            response = await client.get(url, headers=headers)
        elif importing:
            if not __import__('re').fullmatch(r'[A-Za-z0-9_-]+', request.file_id):
                raise HTTPException(400, "Invalid file ID")
            url = f"https://www.googleapis.com/drive/v3/files/{request.file_id}"
            response = await client.get(url, headers=headers, params={"fields":"name,mimeType,size"})
        else:
            response = await client.get('https://www.googleapis.com/drive/v3/files', headers=headers, params={
                'q':"mimeType='application/pdf' and trashed=false", 'pageSize':100,
                'fields':'files(id,name,size),nextPageToken', 'orderBy':'modifiedTime desc'})
        if response.status_code != 200:
            raise HTTPException(400, f"Provider rejected request ({response.status_code}). Check token permissions, expiry and repository.")
        data = response.json()
        if not importing:
            if request.provider == 'drive':
                return {'files':[{'name': f['name'], 'id':f['id'], 'kind':'pdf'} for f in data.get('files',[])], 'note':'Showing up to 100 recent PDFs.'}
            if not isinstance(data, list):
                raise HTTPException(400, 'Enter a folder path to browse')
            return {'files':[{'name': f['name'], 'path':f['path'], 'kind':'folder' if f['type']=='dir' else 'pdf'} for f in data if f['type']=='dir' or f['name'].lower().endswith('.pdf')]}
        if not isinstance(data, dict) or not data.get('name','').lower().endswith('.pdf'):
            raise HTTPException(400, 'Only PDF import is supported')
        limit = settings.max_upload_mb * 1024 * 1024
        if int(data.get('size', 0)) > limit:
            raise HTTPException(400, 'PDF exceeds upload limit')
        if request.provider == 'github':
            if data.get('encoding') != 'base64' or not data.get('content'):
                raise HTTPException(400, 'This GitHub file is too large for the contents API. Download and upload it manually.')
            content = base64.b64decode(data['content'])
        else:
            async with client.stream('GET', url, headers=headers, params={'alt':'media'}) as stream:
                if stream.status_code != 200:
                    raise HTTPException(400, 'Unable to download PDF from Drive')
                content = bytearray()
                async for chunk in stream.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > limit:
                        raise HTTPException(400, 'PDF exceeds upload limit')
                content = bytes(content)
        try:
            doc = await run_in_threadpool(rag_service.add_pdf, data['name'], content)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {'document': doc.__dict__}

@app.post('/api/connectors/browse')
async def browse_connector(request: ConnectorRequest):
    try:
        return await connector_fetch(request)
    except httpx.HTTPError:
        raise HTTPException(502, 'Provider unreachable. Please try again.')

@app.post('/api/connectors/import')
async def import_connector(request: ConnectorRequest):
    try:
        return await connector_fetch(request, True)
    except httpx.HTTPError:
        raise HTTPException(502, 'Provider unreachable. Please try again.')
