"""
settings.py — Application-wide configuration via pydantic-settings.
All values can be overridden by environment variables or a .env file.
"""
import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables / .env file.
    All fields match their corresponding keys in .env.example exactly
    (pydantic-settings is case-insensitive by default).
    """

    # ── LLM ──────────────────────────────────────────────────────────────────
    groq_api_key: str
    llm_model: str = "qwen/qwen3.6-27b"

    # ── Embedding ─────────────────────────────────────────────────────────────
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    # ── Vector Store ─────────────────────────────────────────────────────────
    vector_db_path: str = "/app/data/vectordb"
    vector_db_top_k: int = 6
    relevance_threshold: float = 0.40

    # ── Chunking (used by Phase 1 — overridden by chunking_policy.json) ───────
    chunk_size: int = 500
    chunk_overlap: int = 50

    # ── API ───────────────────────────────────────────────────────────────────
    api_rate_limit: int = 60          # requests per minute
    admin_api_key: str = "changeme"   # X-Admin-Key for /api/ingest endpoint

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",               # ignore extra env vars not declared above
    )


# Module-level singleton — import ``get_settings()`` for injection-friendly
# access (e.g. in retriever.py) or use ``settings`` directly for simple cases.
settings = Settings()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return a cached :class:`Settings` instance.

    Using ``get_settings()`` (rather than the module-level ``settings``
    object) makes it trivial to override settings in tests by clearing
    the cache: ``get_settings.cache_clear()``.
    """
    return Settings()

