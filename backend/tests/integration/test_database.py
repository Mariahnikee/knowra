import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, Engine, Integer, MetaData, Table, insert, select, text

from app.core.config import Settings
from app.main import create_app
from tests.integration.conftest import ALEMBIC_INI

pytestmark = pytest.mark.integration


def test_ready_when_database_is_migrated(engine: Engine, integration_settings: Settings) -> None:
    with TestClient(create_app(integration_settings)) as client:
        response = client.get("/api/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok", "vector_search": "ok"}


def test_models_match_migrations(engine: Engine) -> None:
    with engine.begin() as connection:
        config = Config(ALEMBIC_INI)
        config.attributes["connection"] = connection
        command.check(config)


def test_pgvector_orders_by_cosine_distance(engine: Engine) -> None:
    table = Table(
        "vector_probe",
        MetaData(),
        Column("id", Integer, primary_key=True),
        Column("embedding", Vector(3)),
        prefixes=["TEMPORARY"],
    )
    with engine.connect() as connection:
        table.create(connection)
        connection.execute(
            insert(table),
            [
                {"id": 1, "embedding": [0.0, 1.0, 0.0]},
                {"id": 2, "embedding": [1.0, 0.0, 0.0]},
                {"id": 3, "embedding": [0.9, 0.1, 0.0]},
            ],
        )
        nearest = table.c.embedding.cosine_distance([1.0, 0.0, 0.0])
        ids = connection.scalars(select(table.c.id).order_by(nearest)).all()
        connection.rollback()
    assert list(ids) == [2, 3, 1]


def test_application_role_is_not_a_superuser(engine: Engine) -> None:
    with engine.connect() as connection:
        query = text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")
        assert connection.scalar(query) is False
