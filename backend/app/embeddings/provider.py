"""What the rest of the app needs from an embedding service."""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Annotated, Protocol

from fastapi import Depends, Request

# The size of the vector column. Changing it needs a migration and a full reindex.
DIMENSIONS = 1536


class EmbeddingError(Exception):
    """Embedding failed. The message is safe to log: it never holds a key or document text."""

    def __init__(self, reason: str, *, temporary: bool, daily_limit: bool = False) -> None:
        super().__init__(reason)
        self.temporary = temporary
        self.daily_limit = daily_limit


@dataclass(frozen=True)
class Passage:
    # The file name and heading often name a topic that the text itself does not.
    title: str
    text: str


class EmbeddingProvider(Protocol):
    @property
    def model(self) -> str: ...

    @property
    def min_similarity(self) -> float:
        """The similarity below which a passage is treated as unrelated, on this model's scale."""
        ...

    # Separate methods, because some models treat a question and its answer differently.
    def embed_documents(self, passages: Sequence[Passage]) -> list[list[float]]:
        """Return one vector for each passage, in order, or raise EmbeddingError. May be slow."""
        ...

    def embed_query(self, query: str) -> list[float]:
        """Return the query's vector, or raise EmbeddingError. Someone is waiting for this."""
        ...


class UnconfiguredEmbeddings:
    """Stands in when no API key is set, so everything that needs no embeddings still works."""

    min_similarity = 0.0

    def __init__(self, model: str, setting: str) -> None:
        self.model = model
        self._error = f"{setting} is not set"

    def embed_documents(self, passages: Sequence[Passage]) -> list[list[float]]:
        raise EmbeddingError(self._error, temporary=False)

    def embed_query(self, query: str) -> list[float]:
        raise EmbeddingError(self._error, temporary=False)


def batches(
    texts: Sequence[str], count_tokens: Callable[[str], int], *, max_texts: int, max_tokens: int
) -> Iterator[list[str]]:
    """Group texts, in order, so that each group stays inside both limits."""
    batch: list[str] = []
    total = 0
    for text in texts:
        tokens = count_tokens(text)
        if batch and (len(batch) >= max_texts or total + tokens > max_tokens):
            yield batch
            batch, total = [], 0
        batch.append(text)
        total += tokens
    if batch:
        yield batch


def check_vectors(vectors: list[list[float]], expected: int) -> list[list[float]]:
    # A missing vector would pair passages with the wrong text without any visible error.
    if len(vectors) != expected or any(len(vector) != DIMENSIONS for vector in vectors):
        raise EmbeddingError("The service returned an unexpected result", temporary=True)
    return vectors


def get_embedder(request: Request) -> EmbeddingProvider:
    embedder: EmbeddingProvider = request.app.state.embedder
    return embedder


EmbedderDep = Annotated[EmbeddingProvider, Depends(get_embedder)]
