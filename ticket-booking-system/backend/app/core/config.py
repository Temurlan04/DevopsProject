from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "Ticket Booking System"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+asyncpg://tbs_user:tbs_secret_password@localhost:5432/ticket_booking_db"
    SYNC_DATABASE_URL: str = "postgresql+psycopg2://tbs_user:tbs_secret_password@localhost:5432/ticket_booking_db"
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    JWT_SECRET_KEY: str = "dev-access-secret-key-change-in-production-32chars"
    JWT_REFRESH_SECRET_KEY: str = "dev-refresh-secret-key-change-in-production-32chars"
    TICKET_SIGNING_SECRET: str = "dev-ticket-signing-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    BOOKING_LOCK_TTL_SECONDS: int = 600
    SERVICE_FEE_PERCENT: float = 5.0

    PAYMENT_PROVIDER: str = "mock"
    PAYMENT_SECRET_KEY: str = "mock_webhook_secret_key"

    EMAIL_PROVIDER: str = "console"
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = False
    EMAIL_FROM: str = "no-reply@ticketbookingsystem.local"

    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    MAX_REQUEST_BODY_BYTES: int = 10 * 1024 * 1024
    UPLOAD_DIR: str = "/app/uploads"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
