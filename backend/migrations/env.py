"""Alembic environment. The URL comes from settings unless the caller supplies a connection."""

from alembic import context
from sqlalchemy import Connection

import app.models  # noqa: F401  # registers every table
from app.core.config import get_settings
from app.core.database import Base, build_engine


def run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported; connect to a database.")

supplied: Connection | None = context.config.attributes.get("connection")
if supplied is not None:
    run(supplied)
else:
    engine = build_engine(get_settings())
    with engine.connect() as conn:
        run(conn)
    engine.dispose()
