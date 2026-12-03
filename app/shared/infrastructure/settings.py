"""Typed application settings.

Priority (highest first): environment variables > .env file > defaults.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Python Clean Architecture Template"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = "sqlite:///./tasks.db"
    # Location used for the weather snapshot (default: London).
    weather_latitude: float = 51.5072
    weather_longitude: float = -0.1276
    weather_timeout_seconds: float = 3.0
    # Required, no default: the app refuses to start without a real secret.
    # HS256 needs >= 256 bits. Generate one with: openssl rand -hex 32
    jwt_secret_key: SecretStr = Field(min_length=32)
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
