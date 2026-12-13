"""Embeddings from the OpenAI API."""

from collections.abc import Sequence

import openai

from app.core.tokens import count_tokens
from app.embeddings.provider import (
    DIMENSIONS,
    EmbeddingError,
    Passage,
    batches,
    check_vectors,
)

DEFAULT_MODEL = "text-embedding-3-small"
# Comfortably inside the API's limits for one request.
MAX_BATCH_TEXTS = 256
MAX_BATCH_TOKENS = 200_000
TIMEOUT_SECONDS = 30.0


class OpenAIEmbeddings:
    # Not tried on real data yet.
    min_similarity = 0.2

    def __init__(self, client: openai.OpenAI, model: str) -> None:
        self._client = client
        self.model = model

    def embed_documents(self, passages: Sequence[Passage]) -> list[list[float]]:
        texts = [f"{passage.title}\n{passage.text}" for passage in passages]
        groups = batches(
            texts, count_tokens, max_texts=MAX_BATCH_TEXTS, max_tokens=MAX_BATCH_TOKENS
        )
        return [vector for group in groups for vector in self._embed(group)]

    def embed_query(self, query: str) -> list[float]:
        return self._embed([query])[0]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = self._client.embeddings.create(
                model=self.model, input=texts, dimensions=DIMENSIONS
            )
        except openai.APIStatusError as exc:
            # OpenAI's own message can include part of the key, so it is not passed on.
            raise EmbeddingError(
                f"OpenAI returned {exc.status_code} ({exc.code})", temporary=_is_temporary(exc)
            ) from None
        except openai.APIConnectionError:
            raise EmbeddingError("OpenAI could not be reached", temporary=True) from None
        except openai.OpenAIError as exc:
            raise EmbeddingError(f"OpenAI {type(exc).__name__}", temporary=True) from None

        vectors = [item.embedding for item in sorted(response.data, key=lambda item: item.index)]
        return check_vectors(vectors, len(texts))


def _is_temporary(error: openai.APIStatusError) -> bool:
    if error.code == "insufficient_quota":
        # Sent as a rate limit, but waiting does not add credit to the account.
        return False
    return error.status_code in {408, 409, 429} or error.status_code >= 500
