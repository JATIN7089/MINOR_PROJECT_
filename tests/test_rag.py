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


def test_multilingual_local_retrieval_and_fallback(tmp_path: Path) -> None:
    from app.rag import Chunk, _is_summary_query, _unicode_tokens

    service = RAGService(settings_for(tmp_path))
    service.chunks = [Chunk(text='वार्षिक रिपोर्ट में राजस्व में वृद्धि और बेहतर परिणाम बताए गए हैं।',
                            doc_id='1', filename='report.pdf', page=1, chunk_index=0)]
    service._rebuild_index()
    assert 'राजस्व' in _unicode_tokens('राजस्व में वृद्धि')
    assert service.search('राजस्व में वृद्धि', 2)
    result = asyncio.run(service.answer('राजस्व में वृद्धि', language='hi'))
    assert result['sources']
    assert result['language'] == 'hi'
    assert 'without translation' in result['notice']
    assert _is_summary_query('इसका सारांश बताओ')
    assert not _is_summary_query('इसमें राजस्व कितना है?')


def test_language_api_validation_and_no_results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import app.main as main
    monkeypatch.setattr(main, 'rag_service', RAGService(settings_for(tmp_path)))
    client = TestClient(main.app)
    result = client.post('/api/chat', json={'question': 'नमस्ते', 'language': 'hi'})
    assert result.status_code == 200
    assert result.json()['language'] == 'hi'
    assert 'Cross-language' in result.json()['notice']
    assert client.post('/api/chat', json={'question': 'hi', 'language': 'unknown'}).status_code == 422
    assert client.post('/api/chat', json={'question': 'hi'}).json()['language'] == 'auto'


def test_multilingual_model_query_and_answer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dataclasses import replace
    import httpx
    import json
    from app.rag import SearchResult

    calls = []
    class FakeClient:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, **kwargs):
            calls.append((url, kwargs['json']))
            if url.endswith('/api/chat'):
                content = json.dumps({'query': 'revenue growth', 'summary': False}) if kwargs['json'].get('format') == 'json' else 'राजस्व बढ़ा [Source 1]'
                return httpx.Response(200, json={'message': {'content': content}}, request=httpx.Request('POST', url))
            content = json.dumps({'query': 'revenue growth', 'summary': False}) if 'response_format' in kwargs['json'] else 'राजस्व बढ़ा [Source 1]'
            return httpx.Response(200, json={'choices': [{'message': {'content': content}}]}, request=httpx.Request('POST', url))
    monkeypatch.setattr('app.rag.httpx.AsyncClient', FakeClient)
    source = SearchResult('Revenue grew.', '1', 'report.pdf', 1, 0, 0.8)
    for provider in ('ollama', 'openai'):
        service = RAGService(replace(settings_for(tmp_path / provider), llm_provider=provider, openai_api_key='test'))
        query, summary = asyncio.run(service._understand_query('राजस्व कितना बढ़ा?'))
        assert 'राजस्व' in query and 'revenue growth' in query and not summary
        answer = asyncio.run(service._generate_with_llm('राजस्व कितना बढ़ा?', [source], provider, 'hi'))
        assert '[Source 1]' in answer
        if provider == 'ollama':
            assert calls[-1][1]['keep_alive'] == '5m'
            assert calls[-1][1]['options']['num_ctx'] == 4096
        assert 'Hindi (Devanagari)' in calls[-1][1]['messages'][0]['content']
        asyncio.run(service._generate_with_llm('hola', [source], provider, 'auto'))
        assert "Detect the original question's language" in calls[-1][1]['messages'][0]['content']


def test_model_failure_is_honest_about_translation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dataclasses import replace
    service = RAGService(replace(settings_for(tmp_path), llm_provider='ollama'))
    service.add_pdf('revenue.pdf', make_pdf('Annual revenue grew by fifteen percent during the year.'))
    async def fail(*args, **kwargs):
        raise RuntimeError('offline')
    monkeypatch.setattr(service, '_understand_query', lambda q: _async_query(q))
    monkeypatch.setattr(service, '_generate_with_llm', fail)
    result = asyncio.run(service.answer('revenue growth', language='hi'))
    assert result['mode'] == 'extractive_fallback'
    assert 'original document passages' in result['notice']
    assert result['sources']


async def _async_query(q):
    return q, False


def test_document_preview_and_metadata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import app.main as main
    monkeypatch.setattr(main, 'rag_service', RAGService(settings_for(tmp_path)))
    client = TestClient(main.app)
    pdf = make_pdf('This is a valid PDF used for preview and file size testing.')
    doc = client.post('/api/documents', files={'file': ('test.pdf', pdf, 'application/pdf')}).json()['document']
    listed = client.get('/api/documents').json()['documents'][0]
    assert listed['size_bytes'] == len(pdf)
    response = client.get(f"/api/documents/{doc['id']}/file")
    assert response.status_code == 200 and response.content == pdf
    assert response.headers['content-type'] == 'application/pdf'
    assert response.headers['content-disposition'] == 'inline'
    assert client.get('/api/documents/not-a-document/file').status_code == 404


def test_summary_sources_marked_representative(tmp_path: Path) -> None:
    service = RAGService(settings_for(tmp_path))
    service.add_pdf('report.pdf', make_pdf('A document with key information, insights and conclusions.'))
    response = asyncio.run(service.answer('summarize this document'))
    assert response['sources'][0]['score_kind'] == 'representative'


def test_ollama_failure_returns_actionable_diagnostic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dataclasses import replace
    import httpx

    service = RAGService(replace(settings_for(tmp_path), llm_provider='ollama',
                                 ollama_base_url='http://127.0.0.1:11434',
                                 ollama_model='qwen2.5:3b'))
    service.add_pdf('report.pdf', make_pdf('Swiggy connects restaurants, delivery partners, and customers.'))
    async def original_query(question):
        return question, False
    async def unavailable(*args, **kwargs):
        raise httpx.ConnectError('connection refused')
    monkeypatch.setattr(service, '_understand_query', original_query)
    monkeypatch.setattr(service, '_generate_with_llm', unavailable)

    result = asyncio.run(service.answer('Tell me about Swiggy'))
    assert result['mode'] == 'extractive_fallback'
    assert 'Could not connect to Ollama at http://127.0.0.1:11434' in result['notice']
    assert 'qwen2.5:3b' not in result['notice']  # Don't falsely blame the model on a connection error.
    assert result['sources']


def test_default_ollama_url_is_ipv4_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import Settings
    monkeypatch.delenv('OLLAMA_BASE_URL', raising=False)
    assert Settings.from_env().ollama_base_url == 'http://127.0.0.1:11434'


def test_ollama_missing_model_message(tmp_path: Path) -> None:
    from dataclasses import replace
    import httpx

    service = RAGService(replace(settings_for(tmp_path), llm_provider='ollama', ollama_model='qwen2.5:3b'))
    request = httpx.Request('POST', 'http://127.0.0.1:11434/api/chat')
    response = httpx.Response(404, request=request, text='model not found')
    error = httpx.HTTPStatusError('not found', request=request, response=response)
    notice = service._llm_failure_notice('ollama', error)
    assert 'ollama pull qwen2.5:3b' in notice


def test_ollama_health_checks_reachability_and_installed_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dataclasses import replace
    import httpx
    from app.rag import RAGService

    settings = replace(settings_for(tmp_path), llm_provider='ollama', ollama_model='qwen2.5:3b')
    service = RAGService(settings)
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            calls.append(kwargs)
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, url):
            assert url == 'http://localhost:11434/api/tags'
            return httpx.Response(200, json={'models': [{'name': 'qwen2.5:3b'}]},
                                  request=httpx.Request('GET', url))

    monkeypatch.setattr('app.rag.httpx.AsyncClient', FakeClient)
    status = asyncio.run(service.health_status())
    assert status['llm_reachable'] is True
    assert status['llm_model_available'] is True
    assert calls[0]['trust_env'] is False
