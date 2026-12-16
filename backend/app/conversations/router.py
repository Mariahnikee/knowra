import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy.exc import IntegrityError

from app.answers.prompt import EarlierTurn
from app.answers.provider import AnswerError, AnswerModelDep
from app.answers.service import answer_question
from app.auth.dependencies import CurrentUser, SettingsDep
from app.conversations import repository
from app.conversations.models import Conversation
from app.conversations.schemas import (
    ConversationResponse,
    ConversationSummary,
    QuestionBody,
    TurnResponse,
)
from app.core.database import SessionDep
from app.core.errors import ApiError
from app.documents.service import knowledge_base_not_found
from app.embeddings.provider import EmbedderDep, EmbeddingError
from app.knowledge_bases import repository as knowledge_bases
from app.retrieval.retriever import VectorRetriever
from app.usage.limits import daily_limit_reached, record_usage

logger = logging.getLogger(__name__)
router = APIRouter(tags=["conversations"])

# How many earlier turns the model sees, which is enough to understand a follow-up question.
REMEMBERED_TURNS = 3


def _not_found() -> ApiError:
    return ApiError(404, "conversation_not_found", "This conversation does not exist.")


@router.post("/knowledge-bases/{kb_id}/questions", status_code=201)
def ask(
    kb_id: uuid.UUID,
    body: QuestionBody,
    user: CurrentUser,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbedderDep,
    model: AnswerModelDep,
) -> TurnResponse:
    if knowledge_bases.get_owned(session, user.id, kb_id) is None:
        raise knowledge_base_not_found()
    earlier: list[EarlierTurn] = []
    if body.conversation_id is not None:
        conversation = repository.get_owned(session, user.id, body.conversation_id)
        if conversation is None or conversation.knowledge_base_id != kb_id:
            raise _not_found()
        earlier = [
            EarlierTurn(turn.question, " ".join(claim.text for claim in turn.claims))
            for turn in conversation.turns[-REMEMBERED_TURNS:]
        ]
    record_usage(
        session,
        user.id,
        "question",
        per_minute=settings.questions_per_minute,
        per_day=settings.questions_per_day,
        all_users_per_day=settings.questions_per_day_all_users,
    )
    try:
        answer = answer_question(
            session,
            VectorRetriever(embedder, settings.search_min_similarity),
            model,
            owner_id=user.id,
            knowledge_base_id=kb_id,
            question=body.question,
            earlier=earlier,
        )
    except (AnswerError, EmbeddingError) as exc:
        logger.warning("Question failed: %s", exc)
        if exc.daily_limit:
            raise daily_limit_reached() from exc
        raise ApiError(
            503, "answer_unavailable", "Knowra could not write an answer right now. Try again soon."
        ) from exc

    # Anything may have been deleted while the answer was being written.
    try:
        if body.conversation_id is None:
            current = Conversation(
                knowledge_base_id=kb_id,
                owner_id=user.id,
                title=body.question[: repository.TITLE_CHARACTERS],
            )
            session.add(current)
            session.flush()
        else:
            locked = repository.lock_owned(session, user.id, body.conversation_id)
            if locked is None:
                raise _not_found()
            current = locked
        turn = repository.add_turn(session, current, body.question, answer, model.model)
        response = TurnResponse.build(turn)
        session.commit()
    except IntegrityError as exc:
        raise ApiError(
            409, "documents_changed", "A document changed while the answer was written. Ask again."
        ) from exc
    return response


@router.get("/conversations")
def list_conversations(
    user: CurrentUser,
    session: SessionDep,
    knowledge_base_id: uuid.UUID | None = None,
    containing: Annotated[str, Query(max_length=200, pattern=r"^[^\x00]*$")] = "",
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=repository.MAX_LISTED)] = repository.MAX_LISTED,
) -> list[ConversationSummary]:
    owned = repository.list_owned(
        session,
        user.id,
        knowledge_base_id,
        containing=containing.strip(),
        offset=offset,
        limit=limit,
    )
    return [ConversationSummary.model_validate(item) for item in owned]


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> ConversationResponse:
    conversation = repository.get_owned(session, user.id, conversation_id)
    if conversation is None:
        raise _not_found()
    return ConversationResponse.build(conversation)


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> None:
    if not repository.delete_owned(session, user.id, conversation_id):
        raise _not_found()
    session.commit()
