import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def test_database_password_is_not_exposed(unit_settings: Settings) -> None:
    assert "hunter2" not in repr(unit_settings)
    assert "hunter2" not in unit_settings.model_dump_json()


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)


def test_api_docs_are_disabled_in_production(unit_settings: Settings) -> None:
    production = unit_settings.model_copy(update={"environment": "production"})
    app = create_app(production)
    assert app.docs_url is None
    assert app.openapi_url is None
