"""The numbers and recent items shown on the dashboard and settings pages."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser, SettingsDep
from app.conversations import repository as conversations
from app.conversations.models import Conversation, Turn
from app.conversations.schemas import ConversationSummary
from app.core.database import SessionDep
from app.documents import repository as documents
from app.documents.models import Document, DocumentStatus
from app.documents.schemas import DocumentResponse
from app.knowledge_bases import repository as knowledge_bases
from app.usage.limits import DAY
from app.usage.models import UsageEvent

router = APIRouter(tags=["overview"])

RECENT_ITEMS = 5


class DocumentCounts(BaseModel):
    total: int
    queued: int
    processing: int
    ready: int
    failed: int


class Limits(BaseModel):
    knowledge_bases: int
    documents: int
    questions_per_day: int


class OverviewResponse(BaseModel):
    knowledge_bases: int
    documents: DocumentCounts
    # Questions in saved conversations. Deleting a conversation lowers it.
    questions: int
    # Every question that counts towards the daily limit, even if it was deleted since.
    questions_last_day: int
    limits: Limits
    recent_documents: list[DocumentResponse]
    recent_conversations: list[ConversationSummary]


def _document_counts(session: Session, owner_id: uuid.UUID) -> DocumentCounts:
    rows = session.execute(
        select(Document.status, func.count())
        .where(Document.owner_id == owner_id)
        .group_by(Document.status)
    )
    counts = dict.fromkeys(DocumentStatus, 0) | {
        DocumentStatus(status): count for status, count in rows
    }
    return DocumentCounts(
        total=sum(counts.values()), **{status.value: count for status, count in counts.items()}
    )


@router.get("/overview")
def get_overview(user: CurrentUser, session: SessionDep, settings: SettingsDep) -> OverviewResponse:
    questions = session.scalar(
        select(func.count())
        .select_from(Turn)
        .join(Conversation, Conversation.id == Turn.conversation_id)
        .where(Conversation.owner_id == user.id)
    )
    questions_last_day = session.scalar(
        select(func.count()).where(
            UsageEvent.user_id == user.id,
            UsageEvent.kind == "question",
            UsageEvent.created_at > datetime.now(UTC) - DAY,
        )
    )
    recent_documents = documents.list_owned(session, user.id, limit=RECENT_ITEMS)
    recent_conversations = conversations.list_owned(session, user.id, limit=RECENT_ITEMS)
    return OverviewResponse(
        knowledge_bases=knowledge_bases.count_owned(session, user.id),
        documents=_document_counts(session, user.id),
        questions=questions or 0,
        questions_last_day=questions_last_day or 0,
        limits=Limits(
            knowledge_bases=settings.max_knowledge_bases_per_user,
            documents=settings.max_documents_per_user,
            questions_per_day=settings.questions_per_day,
        ),
        recent_documents=[DocumentResponse.from_document(item) for item in recent_documents],
        recent_conversations=[
            ConversationSummary.model_validate(item) for item in recent_conversations
        ],
    )
