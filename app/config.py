"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    max_upload_mb: int
    chunk_size: int
    chunk_overlap: int
    default_top_k: int
    llm_provider: str
    ollama_base_url: str
    ollama_model: str
    openai_api_key: str | None
    openai_base_url: str
    openai_model: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            data_dir=Path(os.getenv("RAG_DATA_DIR", "data")).resolve(),
            max_upload_mb=int(os.getenv("RAG_MAX_UPLOAD_MB", "20")),
            chunk_size=int(os.getenv("RAG_CHUNK_SIZE", "1200")),
            chunk_overlap=int(os.getenv("RAG_CHUNK_OVERLAP", "180")),
            default_top_k=int(os.getenv("RAG_TOP_K", "4")),
            llm_provider=os.getenv("RAG_LLM_PROVIDER", "auto").lower(),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
            ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        )
