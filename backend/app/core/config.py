"""Application settings, read from environment variables or the repository's .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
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
    max_documents_per_user: int = Field(default=200, ge=1)

    # Uploaded files. Keep this folder outside anything a web server publishes.
    storage_dir: Path = REPO_ROOT / "storage"
    max_upload_bytes: int = Field(default=20 * 1024 * 1024, ge=1024)

    extraction_timeout_seconds: int = Field(default=120, ge=1, le=240)
    chunk_size_tokens: int = Field(default=500, ge=50, le=7000)
    chunk_overlap_tokens: int = Field(default=75, ge=0)

    # Only the chosen provider needs a key. Without it, documents cannot be indexed or searched.
    # After changing the provider or the model, run app.ingestion.reindex.
    embedding_provider: Literal["gemini", "openai"] = "gemini"
    # Left empty, the provider's default model is used.
    embedding_model: str = ""
    gemini_api_key: SecretStr = SecretStr("")
    openai_api_key: SecretStr = SecretStr("")

    # Writes the answers. It uses GEMINI_API_KEY.
    answer_model: str = "gemini-3.5-flash-lite"
    questions_per_minute: int = Field(default=10, ge=1)
    questions_per_day: int = Field(default=100, ge=1)

    # Passages less similar to the question than this are treated as unrelated. Each model has its
    # own scale, so the default comes from the embedding provider.
    search_min_similarity: float | None = Field(default=None, ge=-1, le=1)
    searches_per_minute: int = Field(default=30, ge=1)
    searches_per_day: int = Field(default=500, ge=1)

    @model_validator(mode="after")
    def check_overlap(self) -> Self:
        if self.chunk_overlap_tokens >= self.chunk_size_tokens:
            raise ValueError("CHUNK_OVERLAP_TOKENS must be smaller than CHUNK_SIZE_TOKENS")
        return self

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
