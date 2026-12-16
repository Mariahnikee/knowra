"""Conversation queries. Every lookup takes the owner and filters by it in SQL."""

import uuid
from collections.abc import Sequence
from typing import Any, cast

from sqlalchemy import CursorResult, delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.answers.citations import CheckedAnswer, Citation
from app.conversations.models import AnswerCitation, AnswerClaim, Conversation, Turn
from app.documents.models import DocumentSection

TITLE_CHARACTERS = 200
MAX_LISTED = 100


def list_owned(
    session: Session,
    owner_id: uuid.UUID,
    kb_id: uuid.UUID | None = None,
    *,
    containing: str = "",
    offset: int = 0,
    limit: int = MAX_LISTED,
) -> Sequence[Conversation]:
    """Return the latest first. `containing` looks in every question, not only the title."""
    query = (
        select(Conversation)
        .where(Conversation.owner_id == owner_id)
        .order_by(Conversation.updated_at.desc(), Conversation.id)
        .offset(offset)
        .limit(limit)
    )
    if kb_id is not None:
        query = query.where(Conversation.knowledge_base_id == kb_id)
    if containing:
        query = query.where(
            select(Turn.id)
            .where(
                Turn.conversation_id == Conversation.id,
                Turn.question.icontains(containing, autoescape=True),
            )
            .exists()
        )
    return session.scalars(query).all()


def get_owned(
    session: Session, owner_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation | None:
    """Return the conversation with its turns, claims and citations."""
    citations = (
        selectinload(Conversation.turns)
        .selectinload(Turn.claims)
        .selectinload(AnswerClaim.citations)
        .joinedload(AnswerCitation.document)
    )
    return session.scalar(
        select(Conversation)
        .where(Conversation.id == conversation_id, Conversation.owner_id == owner_id)
        .options(citations)
    )


def delete_owned(session: Session, owner_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
    result = session.execute(
        delete(Conversation).where(
            Conversation.id == conversation_id, Conversation.owner_id == owner_id
        )
    )
    return cast(CursorResult[Any], result).rowcount > 0


def lock_owned(
    session: Session, owner_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation | None:
    """Lock a conversation, so that two answers finishing together get separate positions."""
    return session.scalar(
        select(Conversation)
        .where(Conversation.id == conversation_id, Conversation.owner_id == owner_id)
        .with_for_update()
    )


def add_turn(
    session: Session, conversation: Conversation, question: str, answer: CheckedAnswer, model: str
) -> Turn:
    last = session.scalar(
        select(func.max(Turn.position)).where(Turn.conversation_id == conversation.id)
    )
    turn = Turn(
        conversation_id=conversation.id,
        position=0 if last is None else last + 1,
        question=question,
        complete=answer.complete,
        model=model,
        claims=[
            AnswerClaim(
                position=position,
                text=claim.text,
                citations=[
                    _citation(session, number, citation)
                    for number, citation in enumerate(claim.citations)
                ],
            )
            for position, claim in enumerate(answer.claims)
        ],
    )
    session.add(turn)
    conversation.updated_at = func.now()
    session.flush()
    return turn


def _citation(session: Session, position: int, citation: Citation) -> AnswerCitation:
    page, heading = citation_location(session, citation)
    return AnswerCitation(
        document_id=citation.passage.document_id,
        position=position,
        quote=citation.quote,
        passage_position=citation.passage.position,
        page=page,
        heading=heading,
    )


def citation_location(session: Session, citation: Citation) -> tuple[int | None, str | None]:
    """The page and heading of a quote."""
    # A passage can cross pages. The section that holds the quote's first character is exact.
    section = session.execute(
        select(DocumentSection.page, DocumentSection.heading)
        .where(
            DocumentSection.document_id == citation.passage.document_id,
            DocumentSection.start_offset <= citation.offset,
        )
        .order_by(DocumentSection.start_offset.desc())
        .limit(1)
    ).one_or_none()
    return (section.page, section.heading) if section else (None, None)
