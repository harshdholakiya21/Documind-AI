"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed application settings."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "DocuMind AI"
    APP_ENV: str = "development"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Auth / JWT
    JWT_SECRET_KEY: str = "dev-insecure-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # MongoDB
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "documind_ai"

    # Gemini API & Safeguards
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_MAX_OUTPUT_TOKENS: int = Field(default=700, ge=100, le=8192)
    DAILY_GEMINI_QUOTA_PER_USER: int = Field(default=10, ge=0, le=1000)
    DEMO_ACCESS_CODE: str = ""

    # RAG settings
    EMBEDDING_PROVIDER: Literal["auto", "gemini", "sentence_transformers", "hash"] = "auto"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIM: int = Field(default=384, ge=64, le=3072)
    CHUNK_SIZE: int = Field(default=700, ge=100, le=4000)
    CHUNK_OVERLAP: int = Field(default=120, ge=0, le=1000)
    TOP_K: int = Field(default=5, ge=1, le=20)
    STORAGE_DIR: str = "./storage"

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed CORS origins."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        """Resolve storage directory path relative to backend root."""
        p = Path(self.STORAGE_DIR)
        if not p.is_absolute():
            p = BACKEND_ROOT / p
        return p.resolve()

    @property
    def uploads_path(self) -> Path:
        """Directory storing uploaded PDFs."""
        return self.storage_path / "uploads"

    @property
    def indexes_path(self) -> Path:
        """Directory storing per-user FAISS indexes and chunk metadata."""
        return self.storage_path / "indexes"


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
