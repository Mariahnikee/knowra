"""Knowledge base queries. Every function takes the owner and filters by it in SQL."""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.knowledge_bases.models import KnowledgeBase


def list_owned(session: Session, owner_id: uuid.UUID) -> Sequence[KnowledgeBase]:
    return session.scalars(
        select(KnowledgeBase)
        .where(KnowledgeBase.owner_id == owner_id)
        .order_by(func.lower(KnowledgeBase.name))
    ).all()


def count_owned(session: Session, owner_id: uuid.UUID) -> int:
    query = select(func.count()).where(KnowledgeBase.owner_id == owner_id)
    return session.scalar(query) or 0


def get_owned(session: Session, owner_id: uuid.UUID, kb_id: uuid.UUID) -> KnowledgeBase | None:
    return session.scalar(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.owner_id == owner_id)
    )


def delete_owned(session: Session, owner_id: uuid.UUID, kb_id: uuid.UUID) -> bool:
    deleted = session.scalar(
        delete(KnowledgeBase)
        .where(KnowledgeBase.id == kb_id, KnowledgeBase.owner_id == owner_id)
        .returning(KnowledgeBase.id)
    )
    return deleted is not None
