import pytest

from app.core.config import Settings

# Nothing listens on port 1, so unit tests can never reach a real database by accident.
UNREACHABLE_URL = "postgresql+psycopg://nobody:hunter2@127.0.0.1:1/none"


@pytest.fixture
def unit_settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        database_url=UNREACHABLE_URL,
        database_connect_timeout_seconds=1,
        max_request_bytes=1024,
    )
