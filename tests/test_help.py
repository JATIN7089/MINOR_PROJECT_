import asyncio
from dataclasses import replace

import httpx
from fastapi.testclient import TestClient

from app.help import help_reply
from test_rag import settings_for


def test_pip_offline_languages_and_fallback(tmp_path):
    settings = settings_for(tmp_path)
    assert 'PDF' in asyncio.run(help_reply(settings, 'upload', 'en'))['answer']
    assert 'अपलोड' in asyncio.run(help_reply(settings, 'upload', 'hi'))['answer']
    assert 'upload' in asyncio.run(help_reply(settings, 'upload', 'hinglish'))['answer']
    result = asyncio.run(help_reply(settings, 'upload', 'es'))
    assert result['translated'] is False
    assert result['language'] == 'en'
    assert 'Translation unavailable' in result['notice']


def test_pip_model_translation_sends_only_predefined_help(tmp_path, monkeypatch):
    calls = []
    class FakeClient:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, **kwargs):
            calls.append(kwargs['json'])
            return httpx.Response(200, request=httpx.Request('POST', url),
                                  json={'message': {'content': 'Sube un PDF.'}})
    monkeypatch.setattr('app.help.httpx.AsyncClient', FakeClient)
    settings = replace(settings_for(tmp_path), llm_provider='ollama')
    result = asyncio.run(help_reply(settings, 'upload', 'es'))
    assert result == {'answer': 'Sube un PDF.', 'language': 'es', 'translated': True}
    assert 'Spanish' in calls[0]['messages'][0]['content']
    assert 'Upload a text-based PDF' in calls[0]['messages'][1]['content']


def test_pip_api_validation(tmp_path, monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, 'settings', settings_for(tmp_path))
    client = TestClient(main.app)
    response = client.post('/api/help/reply', json={'topic': 'github', 'language': 'hi'})
    assert response.status_code == 200
    assert 'इम्पोर्ट' in response.json()['answer']
    assert client.post('/api/help/reply', json={'topic': 'arbitrary', 'language': 'hi'}).status_code == 422
    assert client.post('/api/help/reply', json={'topic': 'upload', 'language': 'unsupported'}).status_code == 422
    assert 'petLanguage' in client.get('/static/index.html').text
    assert client.get('/static/pip.js').status_code == 200
