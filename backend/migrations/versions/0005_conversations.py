"""Conversations, answers and citations

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("knowledge_base_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_conversations"),
        sa.ForeignKeyConstraint(
            ["knowledge_base_id", "owner_id"],
            ["knowledge_bases.id", "knowledge_bases.owner_id"],
            name="fk_conversations_knowledge_base_id_owner_id_knowledge_bases",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_conversations_owner_id_updated_at", "conversations", ["owner_id", "updated_at"]
    )
    op.create_index("ix_conversations_knowledge_base_id", "conversations", ["knowledge_base_id"])
    op.create_table(
        "turns",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("complete", sa.Boolean(), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_turns"),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            name="fk_turns_conversation_id_conversations",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "conversation_id", "position", name="uq_turns_conversation_id_position"
        ),
    )
    op.create_table(
        "answer_claims",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("turn_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_answer_claims"),
        sa.ForeignKeyConstraint(
            ["turn_id"], ["turns.id"], name="fk_answer_claims_turn_id_turns", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("turn_id", "position", name="uq_answer_claims_turn_id_position"),
    )
    op.create_table(
        "answer_citations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("claim_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("passage_position", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer()),
        sa.Column("heading", sa.String(300)),
        sa.PrimaryKeyConstraint("id", name="pk_answer_citations"),
        sa.ForeignKeyConstraint(
            ["claim_id"],
            ["answer_claims.id"],
            name="fk_answer_citations_claim_id_answer_claims",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_answer_citations_document_id_documents",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("claim_id", "position", name="uq_answer_citations_claim_id_position"),
    )
    op.create_index("ix_answer_citations_document_id", "answer_citations", ["document_id"])


def downgrade() -> None:
    op.drop_table("answer_citations")
    op.drop_table("answer_claims")
    op.drop_table("turns")
    op.drop_table("conversations")
