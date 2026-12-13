import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.documents.models import Document


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        # The owner is part of the key, so it can never differ from the knowledge base's owner.
        ForeignKeyConstraint(
            ["knowledge_base_id", "owner_id"],
            ["knowledge_bases.id", "knowledge_bases.owner_id"],
            ondelete="CASCADE",
        ),
        Index("ix_conversations_owner_id_updated_at", "owner_id", "updated_at"),
        Index("ix_conversations_knowledge_base_id", "knowledge_base_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    knowledge_base_id: Mapped[uuid.UUID]
    owner_id: Mapped[uuid.UUID]
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    turns: Mapped[list["Turn"]] = relationship(order_by="Turn.position", passive_deletes=True)


class Turn(Base):
    """One question and its answer. A turn without claims means nothing was found."""

    __tablename__ = "turns"
    __table_args__ = (UniqueConstraint("conversation_id", "position"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    question: Mapped[str] = mapped_column(Text)
    complete: Mapped[bool]
    model: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    claims: Mapped[list["AnswerClaim"]] = relationship(
        order_by="AnswerClaim.position", passive_deletes=True
    )


class AnswerClaim(Base):
    __tablename__ = "answer_claims"
    __table_args__ = (UniqueConstraint("turn_id", "position"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    turn_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("turns.id", ondelete="CASCADE"))
    position: Mapped[int]
    text: Mapped[str] = mapped_column(Text)

    citations: Mapped[list["AnswerCitation"]] = relationship(
        order_by="AnswerCitation.position", passive_deletes=True
    )


class AnswerCitation(Base):
    """A quote that was found in the document. Deleting the document deletes it too."""

    __tablename__ = "answer_citations"
    __table_args__ = (UniqueConstraint("claim_id", "position"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    claim_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("answer_claims.id", ondelete="CASCADE"))
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    quote: Mapped[str] = mapped_column(Text)
    passage_position: Mapped[int]
    page: Mapped[int | None]
    heading: Mapped[str | None] = mapped_column(String(300))

    document: Mapped[Document] = relationship()
