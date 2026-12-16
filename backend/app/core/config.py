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
    # Each password check uses 64 MiB, so this many at once can use this many times that.
    password_hash_slots: int = Field(default=4, ge=1, le=32)
    # Defaults to on in production. Turn it off only to run production mode over local HTTP.
    cookie_secure: bool | None = None

    max_knowledge_bases_per_user: int = Field(default=100, ge=1)
    max_documents_per_user: int = Field(default=200, ge=1)

    # Uploaded files: "disk" keeps them in STORAGE_DIR, "database" in PostgreSQL, for hosts whose
    # disk is wiped on every restart. Keep the folder outside anything a web server publishes.
    storage_backend: Literal["disk", "database"] = "disk"
    storage_dir: Path = REPO_ROOT / "storage"
    max_upload_bytes: int = Field(default=20 * 1024 * 1024, ge=1024)

    extraction_timeout_seconds: int = Field(default=120, ge=1, le=240)
    # The most memory the separate process that reads a file may use. Keep it well below the
    # host's own limit, or a hostile file could get the whole service stopped.
    extraction_memory_mb: int = Field(default=1024, ge=128)
    # Processes uploads in a thread of the API, for hosts that offer no separate worker for free.
    run_worker_in_api: bool = False
    chunk_size_tokens: int = Field(default=500, ge=50, le=7000)
    chunk_overlap_tokens: int = Field(default=75, ge=0)

    # Only the chosen provider needs a key. Without it, documents cannot be indexed or searched.
    # After changing the provider or the model, run app.ingestion.reindex.
    embedding_provider: Literal["gemini", "openai"] = "gemini"
    # Left empty, the provider's default model is used.
    embedding_model: str = ""
    gemini_api_key: SecretStr = SecretStr("")
    # How long to wait for one embedding request. A question waits for one or two of these.
    embedding_timeout_seconds: float = Field(default=30, ge=1, le=120)
    openai_api_key: SecretStr = SecretStr("")

    # Writes the answers. It uses GEMINI_API_KEY.
    answer_model: str = "gemini-3.5-flash-lite"
    # Behind a proxy that gives up after a set time, such as Netlify's 26 seconds, this plus the
    # searches before it must stay below that time, so Knowra can explain a timeout itself.
    answer_timeout_seconds: float = Field(default=50, ge=1, le=120)
    questions_per_minute: int = Field(default=10, ge=1)
    questions_per_day: int = Field(default=100, ge=1)
    # Shared by everyone, to keep a public demo inside the AI service's free daily allowance.
    # Unset means no shared limit.
    questions_per_day_all_users: int | None = Field(default=None, ge=1)
    searches_per_day_all_users: int | None = Field(default=None, ge=1)
    signups_per_day_all_users: int | None = Field(default=None, ge=1)

    # The header in which a trusted proxy in front of the API puts the visitor's address, such as
    # x-nf-client-connection-ip on Netlify. Unset, the address of the connection itself is used.
    client_ip_header: str | None = None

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
