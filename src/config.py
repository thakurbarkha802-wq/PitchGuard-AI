"""Configuration management for PitchGuard AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    gemini_api_key: str | None
    gemini_model: str
    embedding_provider: str
    embedding_model: str
    tesseract_cmd: str | None
    chunk_size: int = 600
    chunk_overlap: int = 100
    top_k_retrieval: int = 4

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())


def get_settings() -> Settings:
    """Load settings from the current environment."""
    load_dotenv(override=False)
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        embedding_provider=os.getenv("EMBEDDING_PROVIDER", "local_tfidf").lower(),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-004"),
        tesseract_cmd=os.getenv("TESSERACT_CMD") or None,
    )
