"""Application settings loaded from environment variables."""

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration with environment variable binding.

    Reads from ``.env`` files and validates database URLs and API keys.
    """

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Database
    DATABASE_URL: str = (
        "postgresql+asyncpg://inversion:inversion@localhost:5432/inversion_engine"
    )
    DATABASE_URL_SYNC: str = (
        "postgresql+psycopg2://inversion:inversion@localhost:5432/inversion_engine"
    )

    # Object Storage
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "inversion-documents"
    MINIO_USE_SSL: bool = False

    # App
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    # LLM
    ANTHROPIC_API_KEY: str = ""
    LLM_PROVIDER: str = "claude"
    EXTRACTION_MODEL: str = "claude-sonnet-4-6"
    CHAT_MODEL: str = "claude-sonnet-4-6"

    # Auth
    JWT_SECRET_KEY: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24

    # Job Queue
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_async_url(cls, v: str) -> str:
        if "asyncpg" not in v:
            raise ValueError("DATABASE_URL must use asyncpg driver")
        return v

    @field_validator("DATABASE_URL_SYNC")
    @classmethod
    def validate_sync_url(cls, v: str) -> str:
        if "psycopg2" not in v:
            raise ValueError("DATABASE_URL_SYNC must use psycopg2 driver")
        return v

    @model_validator(mode="after")
    def validate_api_key(self) -> "Settings":
        if not self.ANTHROPIC_API_KEY and self.ENVIRONMENT == "production":
            raise ValueError("ANTHROPIC_API_KEY must be set in production")
        return self

    @property
    def is_dev(self) -> bool:
        return self.ENVIRONMENT in {"development", "test"}


settings = Settings()
