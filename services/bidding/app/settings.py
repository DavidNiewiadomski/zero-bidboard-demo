from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = Field(default="local", alias="ENVIRONMENT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    jwt_secret: str = Field(default="local-dev-only-change-me", alias="JWT_SECRET")
    jwt_audience: str = Field(default="bidding-local", alias="JWT_AUDIENCE")

    database_url: str = Field(
        default="postgresql://bidding:bidding@localhost:5432/bidding",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # Bootstrap: optional until BB-003 localstack; when set, readiness checks ping URLs.
    sqs_queue_urls: list[str] = Field(default_factory=list, alias="SQS_QUEUE_URLS")
    readiness_require_sqs: bool = Field(default=False, alias="READINESS_REQUIRE_SQS")


@lru_cache
def get_settings() -> Settings:
    return Settings()
