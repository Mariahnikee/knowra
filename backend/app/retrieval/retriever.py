"""Finding the passages that best match a question.

Retriever is the seam for other strategies. A hybrid retriever would run this search and a keyword
search, then merge the two ranked lists, without changing anything that calls it.
"""

import uuid
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.documents.models import Chunk, Document
from app.embeddings.provider import EmbeddingProvider
from app.ingestion.types import FileType


@dataclass(frozen=True)
class SearchRequest:
    # The owner and knowledge base are required, so no search can leave them out.
    owner_id: uuid.UUID
    knowledge_base_id: uuid.UUID
    query: str
    limit: int
    document_ids: frozenset[uuid.UUID] | None = None
    file_types: frozenset[FileType] | None = None


@dataclass(frozen=True)
class RetrievedPassage:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    position: int
    start_offset: int
    page_start: int | None
    page_end: int | None
    heading: str | None
    text: str
    similarity: float


class Retriever(Protocol):
    def search(self, session: Session, request: SearchRequest) -> list[RetrievedPassage]:
        """Return the best passages first. Raises EmbeddingError if the query cannot be embedded."""
        ...


class VectorRetriever:
    """Exact cosine search with pgvector.

    Every passage in the knowledge base is compared, so nothing relevant is missed. An approximate
    index would be faster on very large collections, but it can drop results once the owner and
    knowledge base filters are applied.
    """

    def __init__(self, embedder: EmbeddingProvider, min_similarity: float | None = None) -> None:
        self._embedder = embedder
        self._min_similarity = embedder.min_similarity if min_similarity is None else min_similarity

    def search(self, session: Session, request: SearchRequest) -> list[RetrievedPassage]:
        vector = self._embedder.embed_query(request.query)
        distance = Chunk.embedding.cosine_distance(vector)
        query = (
            select(Chunk, Document.filename, (1 - distance).label("similarity"))
            .join(Document, Document.id == Chunk.document_id)
            .where(
                Chunk.owner_id == request.owner_id,
                Chunk.knowledge_base_id == request.knowledge_base_id,
                Document.embedding_model == self._embedder.model,
                distance <= 1 - self._min_similarity,
            )
            .order_by(distance, Chunk.id)
            .limit(request.limit)
        )
        if request.document_ids is not None:
            query = query.where(Chunk.document_id.in_(request.document_ids))
        if request.file_types is not None:
            query = query.where(Document.file_type.in_([t.value for t in request.file_types]))
        return [
            RetrievedPassage(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                filename=filename,
                position=chunk.position,
                start_offset=chunk.start_offset,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                heading=chunk.heading,
                text=chunk.text,
                similarity=similarity,
            )
            for chunk, filename, similarity in session.execute(query)
        ]
