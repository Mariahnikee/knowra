"""Application settings, read from environment variables or the repository's .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Contains the password, so it is kept as a secret to stay out of logs and reprs.
    database_url: SecretStr
    database_connect_timeout_seconds: int = Field(default=5, ge=1, le=60)

    max_request_bytes: int = Field(default=1_048_576, ge=1024)

    session_days: int = Field(default=14, ge=1, le=90)
    # Defaults to on in production. Turn it off only to run production mode over local HTTP.
    cookie_secure: bool | None = None

    max_knowledge_bases_per_user: int = Field(default=100, ge=1)

    @property
    def session_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.environment == "production"

    @property
    def docs_enabled(self) -> bool:
        return self.environment != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
