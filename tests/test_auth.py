from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth import create_auth_router


def test_signup_login_and_logout(tmp_path):
    app = FastAPI()
    app.include_router(create_auth_router(tmp_path))
    client = TestClient(app)
    assert client.get('/api/auth/me').json() == {'user': None}
    response = client.post('/api/auth/signup', json={'email': 'User@Example.com', 'password': 'correct-horse'})
    assert response.status_code == 201
    assert response.json() == {'email': 'user@example.com'}
    assert 'HttpOnly' in response.headers['set-cookie']
    assert client.get('/api/auth/me').json() == {'user': {'email': 'user@example.com'}}
    assert client.post('/api/auth/signup', json={'email': 'user@example.com', 'password': 'correct-horse'}).status_code == 409
    old_cookie = client.cookies.get('paperly_session')
    assert client.post('/api/auth/logout').status_code == 200
    assert client.get('/api/auth/me').json() == {'user': None}
    assert client.get('/api/auth/me', headers={'Cookie': 'paperly_session=' + old_cookie}).json() == {'user': None}
    assert client.post('/api/auth/login', json={'email': 'user@example.com', 'password': 'wrong-pass'}).status_code == 401
    assert client.post('/api/auth/login', json={'email': 'user@example.com', 'password': 'correct-horse'}).status_code == 200
    assert client.get('/api/auth/me').json()['user']['email'] == 'user@example.com'


def test_invalid_credentials(tmp_path):
    app = FastAPI()
    app.include_router(create_auth_router(tmp_path))
    client = TestClient(app)
    assert client.post('/api/auth/signup', json={'email': 'not-an-email', 'password': 'long-enough'}).status_code == 400
    assert client.post('/api/auth/signup', json={'email': 'a@example.com', 'password': 'short'}).status_code == 422
    assert client.post('/api/auth/login', json={'email': 'missing@example.com', 'password': 'long-enough'}).status_code == 401
