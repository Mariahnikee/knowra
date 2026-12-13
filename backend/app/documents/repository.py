"""Document queries. Every function takes the owner and filters by it in SQL."""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.documents.models import Chunk, Document


def list_owned(
    session: Session,
    owner_id: uuid.UUID,
    knowledge_base_id: uuid.UUID | None = None,
    *,
    limit: int | None = None,
) -> Sequence[Document]:
    """Return the newest first, from every knowledge base unless one is given."""
    query = (
        select(Document)
        .where(Document.owner_id == owner_id)
        .order_by(Document.created_at.desc(), Document.id)
        .limit(limit)
    )
    if knowledge_base_id is not None:
        query = query.where(Document.knowledge_base_id == knowledge_base_id)
    return session.scalars(query).all()


def count_owned(session: Session, owner_id: uuid.UUID) -> int:
    return session.scalar(select(func.count()).where(Document.owner_id == owner_id)) or 0


def get_owned(
    session: Session, owner_id: uuid.UUID, document_id: uuid.UUID, *, lock: bool = False
) -> Document | None:
    query = select(Document).where(Document.id == document_id, Document.owner_id == owner_id)
    return session.scalar(query.with_for_update() if lock else query)


def find_by_hash(
    session: Session, owner_id: uuid.UUID, knowledge_base_id: uuid.UUID, sha256: bytes
) -> Document | None:
    return session.scalar(
        select(Document).where(
            Document.owner_id == owner_id,
            Document.knowledge_base_id == knowledge_base_id,
            Document.sha256 == sha256,
        )
    )


def delete_owned(session: Session, owner_id: uuid.UUID, document_id: uuid.UUID) -> str | None:
    """Delete a document and return its storage key, or None if it was not found."""
    return session.scalar(
        delete(Document)
        .where(Document.id == document_id, Document.owner_id == owner_id)
        .returning(Document.storage_key)
    )


def list_passages(
    session: Session, owner_id: uuid.UUID, document_id: uuid.UUID, offset: int, limit: int
) -> tuple[int, Sequence[Chunk]]:
    owned = (Chunk.document_id == document_id, Chunk.owner_id == owner_id)
    total = session.scalar(select(func.count()).select_from(Chunk).where(*owned)) or 0
    items = session.scalars(
        select(Chunk).where(*owned).order_by(Chunk.position).offset(offset).limit(limit)
    ).all()
    return total, items
