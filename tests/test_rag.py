from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.rag import RAGService, chunk_text


def make_pdf(text: str) -> bytes:
    """Create a small, valid one-page PDF containing selectable text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode())
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(pdf)


def settings_for(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        max_upload_mb=20,
        chunk_size=180,
        chunk_overlap=30,
        default_top_k=3,
        llm_provider="extractive",
        ollama_base_url="http://localhost:11434",
        ollama_model="llama3.2",
        openai_api_key=None,
        openai_base_url="https://api.openai.com/v1",
        openai_model="gpt-4o-mini",
    )


def test_chunk_text_creates_overlap() -> None:
    text = "First sentence has useful information. Second sentence adds more detail. " * 8
    chunks = chunk_text(text, size=120, overlap=25)
    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 120 for chunk in chunks)
    assert chunks[0][-20:] in chunks[1][:50]


def test_ingest_search_answer_delete(tmp_path: Path) -> None:
    service = RAGService(settings_for(tmp_path))
    text = (
        "The annual report states that revenue increased by 18 percent. "
        "Operating costs declined due to improved efficiency. "
        "The board approved investment in a new research laboratory."
    )
    doc = service.add_pdf("annual-report.pdf", make_pdf(text))
    assert doc.pages == 1
    assert doc.chunk_count >= 1

    results = service.search("What happened to revenue?", top_k=2)
    assert results
    assert results[0].filename == "annual-report.pdf"
    assert results[0].page == 1

    answer = asyncio.run(service.answer("What happened to revenue?", top_k=2))
    assert "18 percent" in answer["answer"]
    assert answer["sources"]

    reloaded = RAGService(settings_for(tmp_path))
    assert len(reloaded.list_documents()) == 1
    assert reloaded.search("revenue", top_k=1)

    assert reloaded.delete_document(doc.id)
    assert reloaded.list_documents() == []
    assert reloaded.search("revenue", top_k=1) == []


def test_typo_and_summary_queries_still_find_results(tmp_path: Path) -> None:
    service = RAGService(settings_for(tmp_path))
    text = (
        "This document is a summary of the Swiggy business model study. "
        "Revenue increased by 18 percent in the online food delivery market. "
        "Marketing strategies focused on customer behaviour and digital payments. "
        "In conclusion, the study shows strong growth in food delivery services."
    )
    service.add_pdf("swiggy.pdf", make_pdf(text))

    # Misspelled query: "summury of this dovument"
    typo_results = service.search("summury of this dovument", top_k=3)
    assert typo_results, "typo query should still retrieve chunks"

    # Generic summary query should return intro/conclusion chunks
    summary_results = service.search("summary of this document", top_k=3)
    assert summary_results
    assert summary_results[0].filename == "swiggy.pdf"

    answer = asyncio.run(service.answer("summury of this dovument", top_k=3))
    assert answer["mode"] != "no_results"
    assert answer["sources"]


def test_rejects_non_pdf(tmp_path: Path) -> None:
    service = RAGService(settings_for(tmp_path))
    with pytest.raises(ValueError, match="Only PDF"):
        service.add_pdf("notes.txt", b"not a pdf")


def test_api_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import app.main as main

    monkeypatch.setattr(main, "rag_service", RAGService(settings_for(tmp_path)))
    client = TestClient(main.app)

    response = client.post(
        "/api/documents",
        files={"file": ("report.pdf", make_pdf("Cloud adoption reduced infrastructure costs by 25 percent."), "application/pdf")},
    )
    assert response.status_code == 200
    doc_id = response.json()["document"]["id"]

    response = client.post("/api/chat", json={"question": "How much did cloud adoption reduce costs?"})
    assert response.status_code == 200
    payload = response.json()
    assert "25 percent" in payload["answer"]
    assert payload["sources"][0]["page"] == 1

    assert client.delete(f"/api/documents/{doc_id}").status_code == 200
    assert client.get("/api/documents").json()["documents"] == []


def test_connector_browse_and_import(tmp_path, monkeypatch):
    import app.main as main
    import httpx
    import base64
    monkeypatch.setattr(main, 'rag_service', RAGService(settings_for(tmp_path)))
    pdf = make_pdf('Marketing strategy uses digital advertising and customer research.')
    class FakeClient:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, url, **kwargs):
            assert url.startswith('https://api.github.com/repos/')
            data = {'name':'report.pdf', 'size':len(pdf), 'encoding':'base64', 'content':base64.b64encode(pdf).decode()} if url.endswith('report.pdf') else [{'name':'report.pdf','path':'report.pdf','type':'file'}]
            return httpx.Response(200, json=data)
    monkeypatch.setattr(main.httpx, 'AsyncClient', FakeClient)
    client = TestClient(main.app)
    payload = {'provider':'github','token':'test-token','repository':'test/repo'}
    result = client.post('/api/connectors/browse', json=payload)
    assert result.status_code == 200
    assert result.json()['files'][0]['name'] == 'report.pdf'
    result = client.post('/api/connectors/import', json={**payload,'path':'report.pdf'})
    assert result.status_code == 200
    assert main.rag_service.list_documents()
    assert client.post('/api/connectors/browse',json={**payload,'repository':'../repo'}).status_code == 400
