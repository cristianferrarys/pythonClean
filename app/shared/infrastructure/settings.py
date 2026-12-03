"""Typed application settings.

Priority (highest first): environment variables > .env file > defaults.
"""

from functools import lru_cache
from typing import Literal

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


@lru_cache
def get_settings() -> Settings:
    return Settings()
