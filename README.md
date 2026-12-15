# RAG AI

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

**Windows (one command):** From the project folder, double-click `run.bat`, or run this in PowerShell:

```powershell
.\run.bat
```

The launcher creates `.venv` and installs the Python dependencies on first run, then reuses them. It defaults to Ollama with `qwen2.5:3b`, checks the local Ollama server and attempts to start it if needed, then runs the app. If Ollama is not installed or does not respond, the app still starts and clearly reports that it will use extractive fallback. If you use a different Ollama model, set `OLLAMA_MODEL` in PowerShell before launching. Keep the terminal window open; open <http://127.0.0.1:8000> in your browser and press Ctrl+C in the terminal to stop the server.

**macOS/Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open <http://localhost:8000>.

The app starts in extractive mode if no LLM is configured. That means answers are selected directly from the most relevant PDF passages rather than generated.

## Use Ollama (local LLM)

Install Ollama, pull a model, and make sure Ollama is running (the Windows installer normally starts it automatically):

```bash
ollama pull qwen2.5:3b
# Only run this if Ollama is not already running:
ollama serve
```

Then run the app with these PowerShell commands on Windows (set the variables in the same terminal used to start the app):

```powershell
$env:RAG_LLM_PROVIDER="ollama"
$env:OLLAMA_MODEL="qwen2.5:3b"
$env:OLLAMA_BASE_URL="http://127.0.0.1:11434"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On macOS/Linux, run:

```bash
RAG_LLM_PROVIDER=ollama OLLAMA_MODEL=qwen2.5:3b uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The chat request allows up to three minutes for a cold/local model to answer and keeps Ollama warm for five minutes. If generation still fails, the chat response gives a specific connection, timeout, or missing-model hint, and the app terminal logs the underlying error. `/api/health` reports the configured provider and model and checks whether local Ollama is reachable and has that model installed. Ollama calls bypass system HTTP proxies so local requests are not accidentally routed through one.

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
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama server URL |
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
pytest -q
```

## Accounts

Open **Settings → Sign in** to sign in or create a local account. Account passwords are salted and hashed; sessions expire after seven days. Account data is stored in `accounts.sqlite3` inside `RAG_DATA_DIR`.

**Important:** Accounts do not protect or isolate the document library or APIs. All users and unauthenticated visitors share access to the same documents. This basic local account feature has no password reset, email verification, or login rate limiting and is not intended as production authentication. Do not expose it publicly with sensitive documents without adding proper access control and production security.

## Chat answer language

Choose **Auto** to ask a configured multilingual model to reply in the question's language and script, or select an explicit answer language (including Hindi and Hinglish). The selection is saved in the browser. `POST /api/chat` also accepts an optional `language` field, defaulting to `auto` (for example, `"hi"` or `"hinglish"`).

Cross-language retrieval and translated answers need an available multilingual Ollama or OpenAI-compatible model. The app sends the question to that provider to help rewrite it for search and sends retrieved passages for answering. Model language detection and translation can be imperfect. With no model, or when the model is unavailable, the local TF-IDF retriever works on matching terms and the answer quotes the original document text without translation; searching in the PDF's own language works best. Source snippets always stay in the original language. Scanned PDFs still require OCR.

The Pip help assistant has its own **Reply language** selector. Its prepared English, Hindi, and Hinglish help replies work offline. Other selected languages require a configured multilingual model; if unavailable, Pip explicitly falls back to English. Auto uses approximate script and keyword detection, so manual selection can be more accurate. Pip is a keyword-based app guide, not a general multilingual conversational model; its topic matching is limited. Only the selected help topic's prewritten response, not the user's question, is sent to the provider for translation.

## RAG AI frontend

The React UI uses Vite, Tailwind CSS, Lucide and Framer Motion. A built copy is served by FastAPI at `/`, so the Python quick start works without a frontend dev server. After editing the frontend, rebuild it with:

```bash
cd frontend
npm ci
npm run build
```

For frontend development, run FastAPI on port 8000 and `npm run dev` in `frontend`. The Vite dev server proxies `/api` and `/login` to the Python server; its application path is `/static/frontend/`.

Chat history and response feedback are stored in browser local storage, including questions, answers and source snippets. They are device/browser-local, not tied to accounts; clear them through Chat History or browser storage. Document indexing, model calls, imports, and authentication continue to use the existing backend. The library and document preview remain shared and are not protected by account login. Analytics notes that embeddings are not configured when using local TF-IDF; representative summary chunks are labeled as such instead of displaying their synthetic ranking as similarity. Voice input is a disabled placeholder. Processing stages are not fabricated.

Collections and recently accessed files are stored only in the current browser. Collections are organizational labels and do not restrict the documents searched by RAG. Use the collection filter in All Documents to view a collection. Citation links open the PDF at the relevant page when the browser PDF viewer supports page fragments. Only PDF ingestion is currently supported; DOCX and TXT are not enabled.

### Appearance and motion

Use the sun/moon control in the top bar (or **Settings → Appearance**) to switch between light and dark themes. The selection is stored locally in the browser and also applies to the sign-in page. The companion and ambient effects respect the device's reduced-motion preference; the mascot's speaking motion indicates an in-progress or recently received reply and does not provide audio.
