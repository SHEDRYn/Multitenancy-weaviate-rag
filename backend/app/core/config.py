from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import Literal


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ─── Database ──────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://raguser:password@postgres:5432/ragdb"

    # ─── Weaviate ──────────────────────────────────────────────────────────
    WEAVIATE_URL: str = "http://weaviate:8080"
    WEAVIATE_GRPC_HOST: str = "weaviate"
    WEAVIATE_GRPC_PORT: int = 50051
    WEAVIATE_API_KEY: str = "changeme"

    # ─── Redis / Celery ────────────────────────────────────────────────────
    REDIS_URL: str = "redis://redis:6379/0"

    # ─── JWT ───────────────────────────────────────────────────────────────
    SECRET_KEY: str = "changeme-use-secrets-token-hex-32-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ─── LLM ───────────────────────────────────────────────────────────────
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_API_KEY: str = ""
    LLM_API_BASE: str = ""           # пусто = дефолтный OpenAI URL

    # ─── Embedding ─────────────────────────────────────────────────────────
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_API_BASE: str = ""     # пусто = дефолтный OpenAI URL
    EMBEDDING_BATCH_SIZE: int = 512  # макс. текстов за один API-запрос

    # ─── Document Processing ───────────────────────────────────────────────
    MAX_FILE_SIZE_MB: int = 50
    CHUNK_SIZE: int = 512       # токенов
    CHUNK_OVERLAP: int = 50     # токенов

    # ─── App ───────────────────────────────────────────────────────────────
    APP_NAME: str = "RAG Knowledge Base"
    DEBUG: bool = False
    ENVIRONMENT: Literal["development", "production"] = "development"

    @property
    def MAX_FILE_SIZE_BYTES(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024

    @property
    def WEAVIATE_HTTP_HOST(self) -> str:
        url = self.WEAVIATE_URL.replace("http://", "").replace("https://", "")
        return url.split(":")[0]

    @property
    def WEAVIATE_HTTP_PORT(self) -> int:
        url = self.WEAVIATE_URL.replace("http://", "").replace("https://", "")
        parts = url.split(":")
        return int(parts[1]) if len(parts) > 1 else 8080

    @property
    def WEAVIATE_SECURE(self) -> bool:
        return self.WEAVIATE_URL.startswith("https://")


settings = Settings()
