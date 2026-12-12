"""Fixtures for tests that run against a real PostgreSQL database with pgvector."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, make_url

from app.core.config import REPO_ROOT, Settings
from app.core.database import build_engine

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


class DatabaseTestSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")
    test_database_url: SecretStr


@pytest.fixture(scope="session")
def integration_settings() -> Settings:
    # Missing configuration fails here on purpose: skipping would hide untested code.
    url = DatabaseTestSettings().test_database_url
    database = make_url(url.get_secret_value()).database or ""
    if not database.endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must name a database ending in _test.", returncode=2)
    return Settings(_env_file=None, environment="test", database_url=url)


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
