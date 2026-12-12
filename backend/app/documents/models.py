import uuid
from datetime import datetime
from enum import StrEnum

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.embeddings.provider import DIMENSIONS


class DocumentStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["knowledge_base_id", "owner_id"],
            ["knowledge_bases.id", "knowledge_bases.owner_id"],
            ondelete="CASCADE",
        ),
        # The same file cannot be processed twice in one knowledge base.
        UniqueConstraint("knowledge_base_id", "sha256"),
        UniqueConstraint("id", "knowledge_base_id", "owner_id"),
        CheckConstraint("status IN ('queued', 'processing', 'ready', 'failed')", name="status"),
        Index("ix_documents_owner_id", "owner_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    knowledge_base_id: Mapped[uuid.UUID]
    owner_id: Mapped[uuid.UUID]
    filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(10))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[bytes] = mapped_column(LargeBinary(32))
    storage_key: Mapped[str] = mapped_column(String(32), unique=True)
    status: Mapped[str] = mapped_column(String(20), default=DocumentStatus.QUEUED)
    failure_code: Mapped[str | None] = mapped_column(String(20))
    page_count: Mapped[int | None]
    chunk_count: Mapped[int | None]
    # Vectors from different models cannot be compared, so searches check this.
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DocumentSection(Base):
    """Extracted text of one page or headed part. Offsets count from the start of the document."""

    __tablename__ = "document_sections"

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(primary_key=True)
    start_offset: Mapped[int]
    page: Mapped[int | None]
    heading: Mapped[str | None] = mapped_column(String(300))
    text: Mapped[str] = mapped_column(Text)


class Chunk(Base):
    """A passage for retrieval. It repeats the owner so that searches can filter on one table."""

    __tablename__ = "chunks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "knowledge_base_id", "owner_id"],
            ["documents.id", "documents.knowledge_base_id", "documents.owner_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("document_id", "position"),
        Index("ix_chunks_knowledge_base_id_owner_id", "knowledge_base_id", "owner_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID]
    knowledge_base_id: Mapped[uuid.UUID]
    owner_id: Mapped[uuid.UUID]
    position: Mapped[int]
    start_offset: Mapped[int]
    end_offset: Mapped[int]
    page_start: Mapped[int | None]
    page_end: Mapped[int | None]
    heading: Mapped[str | None] = mapped_column(String(300))
    token_count: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(DIMENSIONS), deferred=True)


class IngestionJob(Base):
    """Work waiting for, or held by, a worker. The row is removed when the work ends."""

    __tablename__ = "ingestion_jobs"

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    attempts: Mapped[int] = mapped_column(default=0)
    # When the job may next be taken. While a worker holds it, this is when its lease runs out.
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    lease_id: Mapped[uuid.UUID | None]
