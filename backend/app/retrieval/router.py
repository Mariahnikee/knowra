import logging
import uuid
from typing import Annotated

from fastapi import APIRouter
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.auth.dependencies import CurrentUser, SettingsDep
from app.core.database import SessionDep
from app.core.errors import ApiError
from app.documents.service import knowledge_base_not_found
from app.embeddings.provider import EmbedderDep, EmbeddingError
from app.ingestion.normalize import normalize
from app.ingestion.types import FileType
from app.knowledge_bases import repository as knowledge_bases
from app.retrieval.retriever import SearchRequest, VectorRetriever
from app.usage.limits import daily_limit_reached, record_usage

logger = logging.getLogger(__name__)
router = APIRouter(tags=["search"])


def _not_blank(value: str) -> str:
    if not value:
        raise ValueError("must contain some text")
    return value


# Cleaned the same way as documents, so both sides of a comparison look alike.
QueryText = Annotated[
    str, StringConstraints(max_length=1000), AfterValidator(normalize), AfterValidator(_not_blank)
]


class SearchBody(BaseModel):
    query: QueryText
    limit: int = Field(default=8, ge=1, le=20)
    document_ids: frozenset[uuid.UUID] | None = Field(default=None, min_length=1, max_length=50)
    file_types: frozenset[FileType] | None = Field(default=None, min_length=1)


class SearchResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID
    filename: str
    position: int
    page_start: int | None
    page_end: int | None
    heading: str | None
    text: str
    similarity: float


class SearchResponse(BaseModel):
    results: list[SearchResult]


@router.post("/knowledge-bases/{kb_id}/search")
def search(
    kb_id: uuid.UUID,
    body: SearchBody,
    user: CurrentUser,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbedderDep,
) -> SearchResponse:
    if knowledge_bases.get_owned(session, user.id, kb_id) is None:
        raise knowledge_base_not_found()
    record_usage(
        session,
        user.id,
        "search",
        per_minute=settings.searches_per_minute,
        per_day=settings.searches_per_day,
        all_users_per_day=settings.searches_per_day_all_users,
    )
    request = SearchRequest(
        owner_id=user.id,
        knowledge_base_id=kb_id,
        query=body.query,
        limit=body.limit,
        document_ids=body.document_ids,
        file_types=body.file_types,
    )
    try:
        passages = VectorRetriever(embedder, settings.search_min_similarity).search(
            session, request
        )
    except EmbeddingError as exc:
        logger.warning("Search failed: %s", exc)
        if exc.daily_limit:
            raise daily_limit_reached() from exc
        raise ApiError(
            503, "search_unavailable", "Search is not available right now. Try again later."
        ) from exc
    return SearchResponse(results=[SearchResult.model_validate(p) for p in passages])
