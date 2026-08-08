"""Environment-driven configuration. Nothing here is a secret default;
production values come entirely from the environment / secrets manager."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENV: str = "development"
    SECRET_KEY: str = "dev-secret-change-me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8

    DATABASE_URL: str = "postgresql+psycopg://tradescore:tradescore@localhost:5432/tradescore"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    S3_ENDPOINT_URL: str | None = None  # None -> real AWS S3; set for MinIO/other S3-compatible
    S3_BUCKET: str = "tradescore-documents"
    S3_ACCESS_KEY: str | None = None
    S3_SECRET_KEY: str | None = None
    S3_REGION: str = "us-east-1"

    ANTHROPIC_API_KEY: str | None = None
    ANTHROPIC_MODEL: str = "claude-sonnet-4-6"

    VOYAGE_API_KEY: str | None = None

    # Ingestion mailbox (IMAP). Leave unset to disable the email listener.
    INTAKE_IMAP_HOST: str | None = None
    INTAKE_IMAP_USER: str | None = None
    INTAKE_IMAP_PASSWORD: str | None = None
    INTAKE_IMAP_FOLDER: str = "INBOX"

    # Trade.gov key for Consolidated Screening List / other gated feeds.
    TRADE_GOV_API_KEY: str | None = None

    CORS_ORIGINS: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
