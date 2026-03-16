from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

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

    # LLM
    ANTHROPIC_API_KEY: str = ""
    LLM_PROVIDER: str = "claude"
    EXTRACTION_MODEL: str = "claude-sonnet-4-20250514"

    # Job Queue
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # App
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"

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

    @property
    def is_dev(self) -> bool:
        return self.ENVIRONMENT == "development"


settings = Settings()
