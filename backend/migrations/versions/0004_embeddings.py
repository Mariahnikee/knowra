"""Embeddings and usage limits

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Passages made before this change have no embedding, so their documents are processed again.
    op.execute("DELETE FROM chunks")
    op.execute(
        "INSERT INTO ingestion_jobs (document_id, attempts) "
        "SELECT id, 0 FROM documents WHERE status = 'ready' ON CONFLICT DO NOTHING"
    )
    op.execute("UPDATE documents SET status = 'queued' WHERE status = 'ready'")
    op.add_column("chunks", sa.Column("embedding", Vector(1536), nullable=False))
    op.add_column("documents", sa.Column("embedding_model", sa.String(100)))
    op.create_table(
        "usage_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_usage_events"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_usage_events_user_id_users", ondelete="CASCADE"
        ),
    )
    op.create_index(
        "ix_usage_events_user_id_kind", "usage_events", ["user_id", "kind", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("usage_events")
    op.drop_column("documents", "embedding_model")
    op.drop_column("chunks", "embedding")
