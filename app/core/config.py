from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Loaded from environment variables / .env. Insecure values are never defaulted."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "Booking Service"
    DEBUG: bool = False
    DATABASE_URL: str = "postgresql+asyncpg://booking:booking@localhost:5432/booking"

    # No default on purpose: a published default secret lets anyone forge tokens.
    SECRET_KEY: SecretStr = Field(min_length=32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, gt=0)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=30, gt=0)

    ENABLE_DOCS: bool = False
    CORS_ORIGINS: list[str] = []  # JSON list, e.g. ["https://app.example.com"]
    LOG_LEVEL: str = "INFO"
    RATE_LIMIT_ENABLED: bool = True

    DB_POOL_SIZE: int = Field(default=10, gt=0)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0)
    DB_POOL_TIMEOUT_SECONDS: float = 5
    DB_STATEMENT_TIMEOUT_MS: int = 10_000
    DB_LOCK_TIMEOUT_MS: int = 3_000

    MAX_BOOKING_HOURS: int = Field(default=24, gt=0)
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
