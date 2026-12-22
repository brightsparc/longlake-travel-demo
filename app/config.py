from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings, read from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="APP_", extra="ignore")

    name: str = "Longlake API"
    version: str = "0.1.0"
    debug: bool = False
    docs_enabled: bool = True
    cors_origins: list[str] = []


@lru_cache
def get_settings() -> Settings:
    return Settings()
