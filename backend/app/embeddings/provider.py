"""What the rest of the app needs from an embedding service."""

from collections.abc import Sequence
from typing import Annotated, Protocol

from fastapi import Depends, Request

# The size of the vector column. Changing it needs a migration and a full reindex.
DIMENSIONS = 1536


class EmbeddingError(Exception):
    """Embedding failed. The message is safe to log: it never holds a key or document text."""

    def __init__(self, reason: str, *, temporary: bool) -> None:
        super().__init__(reason)
        self.temporary = temporary


class EmbeddingProvider(Protocol):
    @property
    def model(self) -> str: ...

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector for each text, in order, or raise EmbeddingError."""
        ...


def get_embedder(request: Request) -> EmbeddingProvider:
    embedder: EmbeddingProvider = request.app.state.embedder
    return embedder


EmbedderDep = Annotated[EmbeddingProvider, Depends(get_embedder)]
