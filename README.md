# PDF RAG Studio

A working Retrieval-Augmented Generation app for PDF documents. It uses local TF-IDF retrieval, so it works immediately without API keys, and can optionally generate grounded answers with Ollama or any OpenAI-compatible API.

## Features

- Upload and index one or more PDFs
- Extract text page by page and create overlapping chunks
- Retrieve relevant passages locally with TF-IDF
- Ask questions through a clean web interface
- See source filenames, page numbers, and snippets for every answer
- Persist documents and the search index across restarts
- Optional LLM generation with automatic extractive fallback
- Delete documents from the knowledge base

## Quick start

```bash
cd rag_pdf_app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open <http://localhost:8000>.

The app starts in extractive mode if no LLM is configured. That means answers are selected directly from the most relevant PDF passages rather than generated.

## Use Ollama (local LLM)

Install Ollama, pull a model, and start Ollama:

```bash
ollama pull llama3.2
ollama serve
```

Then run the app with:

```bash
OLLAMA_MODEL=llama3.2 uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

If Ollama is unavailable when a question is asked, the app automatically returns an extractive answer.

## Use an OpenAI-compatible API

```bash
export OPENAI_API_KEY="your-key"
export OPENAI_MODEL="gpt-4o-mini"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

For another compatible provider, also set `OPENAI_BASE_URL`, for example:

```bash
export OPENAI_BASE_URL="https://api.groq.com/openai/v1"
export OPENAI_MODEL="llama-3.3-70b-versatile"
```

## Configuration

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `RAG_DATA_DIR` | `data` | Uploaded PDFs and persisted index |
| `RAG_MAX_UPLOAD_MB` | `20` | Maximum PDF upload size |
| `RAG_CHUNK_SIZE` | `1200` | Characters per chunk |
| `RAG_CHUNK_OVERLAP` | `180` | Overlapping characters between chunks |
| `RAG_TOP_K` | `4` | Passages retrieved per question |
| `RAG_LLM_PROVIDER` | `auto` | `auto`, `ollama`, `openai`, or `extractive` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3.2` | Ollama model name |
| `OPENAI_API_KEY` | unset | OpenAI-compatible API key |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible base URL |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI-compatible model name |

## API

- `GET /api/health` — service and index status
- `GET /api/documents` — list indexed documents
- `POST /api/documents` — upload a PDF using multipart form field `file`
- `DELETE /api/documents/{doc_id}` — remove a document
- `POST /api/chat` — ask a question

Example:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the document about?","top_k":4}'
```

## How it works

```text
PDF upload → page text extraction → overlapping chunks → TF-IDF index
                                                              ↓
Question → TF-IDF similarity search → top relevant chunks → optional LLM
                                                              ↓
                                            answer + source citations
```

The current retriever is deliberately lightweight and local. For larger or multilingual knowledge bases, the next upgrade is to replace TF-IDF with a sentence-transformer embedding model and a vector database such as Chroma, Qdrant, or FAISS.

## Limitations

- Scanned or image-only PDFs need OCR before upload.
- Very large PDFs may need asynchronous ingestion and a dedicated vector store.
- Extractive mode selects relevant sentences; it does not paraphrase or reason across passages like an LLM.

## Tests

```bash
cd rag_pdf_app
pytest -q
```
