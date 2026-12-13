"""Fixtures for tests that run against a real PostgreSQL database with pgvector."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Protocol

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, make_url, text

from app.core.config import REPO_ROOT, Settings
from app.core.database import build_engine
from app.core.storage import FileStorage
from app.ingestion import worker
from app.main import create_app
from tests.fakes import FakeAnswers, FakeEmbeddings

Work = Callable[[], int]
PASSWORD = "correct horse battery"
ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


class DatabaseTestSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")
    test_database_url: SecretStr


@pytest.fixture(scope="session")
def integration_settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    # Missing configuration fails here on purpose: skipping would hide untested code.
    url = DatabaseTestSettings().test_database_url
    database = make_url(url.get_secret_value()).database or ""
    if not database.endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must name a database ending in _test.", returncode=2)
    return Settings(
        _env_file=None,
        environment="test",
        database_url=url,
        storage_dir=tmp_path_factory.mktemp("storage"),
        max_upload_bytes=64 * 1024,
    )


@pytest.fixture(scope="session")
def engine(integration_settings: Settings) -> Iterator[Engine]:
    test_engine = build_engine(integration_settings)
    with test_engine.begin() as connection:
        config = Config(ALEMBIC_INI)
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
        command.upgrade(config, "head")
    yield test_engine
    test_engine.dispose()


class SignUp(Protocol):
    def __call__(self, name: str) -> TestClient: ...


@pytest.fixture
def app(engine: Engine, integration_settings: Settings) -> Iterator[FastAPI]:
    """The application with empty tables."""
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, auth_attempts CASCADE"))
    application = create_app(integration_settings)
    application.state.embedder = FakeEmbeddings()
    application.state.answer_model = FakeAnswers()
    yield application
    application.state.engine.dispose()


@pytest.fixture
def anonymous(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture
def sign_up(app: FastAPI) -> SignUp:
    """Create an account and return a client logged in to it, with its own cookies."""

    def create(name: str) -> TestClient:
        client = TestClient(app)
        response = client.post("/api/auth/signup", json=account(name))
        assert response.status_code == 201, response.text
        return client

    return create


@pytest.fixture
def embedder(app: FastAPI) -> FakeEmbeddings:
    """The embedder shared by the API and the worker."""
    fake: FakeEmbeddings = app.state.embedder
    return fake


@pytest.fixture
def answers(app: FastAPI) -> FakeAnswers:
    fake: FakeAnswers = app.state.answer_model
    return fake


@pytest.fixture
def storage(integration_settings: Settings) -> FileStorage:
    return FileStorage(integration_settings.storage_dir)


@pytest.fixture
def work(
    engine: Engine,
    integration_settings: Settings,
    storage: FileStorage,
    embedder: FakeEmbeddings,
) -> Work:
    """Run the real worker until nothing is due. Returns the number of jobs it took."""

    def run() -> int:
        jobs = 0
        while worker.process_next(engine, storage, integration_settings, embedder):
            jobs += 1
        return jobs

    return run


def new_kb(client: TestClient, name: str = "Policies") -> str:
    return str(client.post("/api/knowledge-bases", json={"name": name}).json()["id"])


def upload(client: TestClient, kb_id: str, name: str, data: bytes) -> Any:
    return client.post(f"/api/knowledge-bases/{kb_id}/documents", files={"file": (name, data)})


def upload_ok(client: TestClient, kb_id: str, name: str, data: bytes) -> str:
    response = upload(client, kb_id, name, data)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def account(name: str) -> dict[str, str]:
    return {"name": name, "email": f"{name.lower()}@example.com", "password": PASSWORD}
