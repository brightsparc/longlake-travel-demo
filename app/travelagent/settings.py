from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class TravelSettings(BaseSettings):
    """Travel agent settings."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: SecretStr = SecretStr(
        "postgres://travel:travel@localhost:5432/travel?sslmode=disable"
    )
    agent_service_token: SecretStr | None = None
    console_api_key: SecretStr | None = None  # the approvals console's key to /v1
    recipe_dir: Path = Path("recipes/travelagent")
    smtp_url: str = "smtp://127.0.0.1:1025"
    mail_from: str = "travel@longlake.example"
    judge_base_url: str = "https://api.openai.com/v1"
    judge_model: str = "gpt-6-sol"
    judge_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None  # the judge's key when it has none of its own
    # Host headers the MCP endpoints accept, as a DNS-rebinding guard. `:*` is any port.
    mcp_allowed_hosts: list[str] = ["localhost:*", "127.0.0.1:*", "host.docker.internal:*"]


@lru_cache
def get_travel_settings() -> TravelSettings:
    return TravelSettings()
