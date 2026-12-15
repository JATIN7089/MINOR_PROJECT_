"""Local account and session endpoints (the document library remains shared)."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

COOKIE = "paperly_session"
SESSION_SECONDS = 60 * 60 * 24 * 7
ITERATIONS = 310_000
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+\Z")


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)


def create_auth_router(data_dir: Path) -> APIRouter:
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "accounts.sqlite3"

    def connect() -> sqlite3.Connection:
        db = sqlite3.connect(db_path, timeout=10)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    with connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                salt BLOB NOT NULL, password_hash BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                expires_at INTEGER NOT NULL
            );
        """)

    def normalized_email(value: str) -> str:
        email = value.strip().lower()
        if not EMAIL.fullmatch(email):
            raise HTTPException(status_code=400, detail="Please enter a valid email address.")
        return email

    def password_hash(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)

    def start_session(db: sqlite3.Connection, user_id: int, request: Request, response: Response) -> None:
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (int(time.time()),))
        db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                   (hashlib.sha256(token.encode()).hexdigest(), user_id, int(time.time()) + SESSION_SECONDS))
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
                            secure=request.url.scheme == "https", samesite="lax", path="/")

    router = APIRouter(prefix="/api/auth", tags=["accounts"])

    @router.post("/signup", status_code=201)
    def signup(credentials: Credentials, request: Request, response: Response) -> dict:
        email = normalized_email(credentials.email)
        salt = secrets.token_bytes(16)
        hashed = password_hash(credentials.password, salt)
        with connect() as db:
            try:
                cursor = db.execute("INSERT INTO users (email, salt, password_hash) VALUES (?, ?, ?)",
                                    (email, salt, hashed))
            except sqlite3.IntegrityError:
                raise HTTPException(status_code=409, detail="An account with this email already exists.")
            start_session(db, cursor.lastrowid, request, response)
        return {"email": email}

    @router.post("/login")
    def login(credentials: Credentials, request: Request, response: Response) -> dict:
        email = normalized_email(credentials.email)
        with connect() as db:
            user = db.execute("SELECT id, salt, password_hash FROM users WHERE email = ?", (email,)).fetchone()
            # Do a password hash even for unknown emails to reduce timing differences.
            computed = password_hash(credentials.password, user[1] if user else b"\0" * 16)
            if not user or not hmac.compare_digest(computed, user[2]):
                raise HTTPException(status_code=401, detail="Incorrect email or password.")
            start_session(db, user[0], request, response)
        return {"email": email}

    @router.get("/me")
    def me(request: Request) -> dict:
        token = request.cookies.get(COOKIE, "")
        with connect() as db:
            user = db.execute("""SELECT users.email FROM sessions JOIN users ON users.id = sessions.user_id
                                  WHERE token_hash = ? AND expires_at > ?""",
                              (hashlib.sha256(token.encode()).hexdigest(), int(time.time()))).fetchone()
        return {"user": {"email": user[0]} if user else None}

    @router.post("/logout")
    def logout(request: Request, response: Response) -> dict:
        token = request.cookies.get(COOKIE, "")
        with connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))
        response.delete_cookie(COOKIE, path="/", httponly=True, samesite="lax")
        return {"ok": True}

    return router
