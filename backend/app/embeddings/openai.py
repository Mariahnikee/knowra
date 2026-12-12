"""Embeddings from the OpenAI API."""

from collections.abc import Iterator, Sequence

import openai

from app.core.config import Settings
from app.core.tokens import count_tokens
from app.embeddings.provider import DIMENSIONS, EmbeddingError, EmbeddingProvider

# Comfortably inside the API's limits for one request.
MAX_BATCH_TEXTS = 256
MAX_BATCH_TOKENS = 200_000
TIMEOUT_SECONDS = 30.0


class OpenAIEmbeddings:
    def __init__(self, client: openai.OpenAI, model: str) -> None:
        self._client = client
        self.model = model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [vector for batch in _batches(texts) for vector in self._embed_batch(batch)]

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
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
        # A missing vector would pair passages with the wrong text without any visible error.
        if len(vectors) != len(texts) or any(len(vector) != DIMENSIONS for vector in vectors):
            raise EmbeddingError("OpenAI returned an unexpected result", temporary=True)
        return vectors


class UnconfiguredEmbeddings:
    """Stands in when no API key is set, so everything that needs no embeddings still works."""

    def __init__(self, model: str) -> None:
        self.model = model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        raise EmbeddingError("OPENAI_API_KEY is not set", temporary=False)


def build_embedder(settings: Settings) -> EmbeddingProvider:
    key = settings.openai_api_key.get_secret_value().strip()
    if not key:
        return UnconfiguredEmbeddings(settings.embedding_model)
    client = openai.OpenAI(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=2)
    return OpenAIEmbeddings(client, settings.embedding_model)


def _is_temporary(error: openai.APIStatusError) -> bool:
    if error.code == "insufficient_quota":
        # Sent as a rate limit, but waiting does not add credit to the account.
        return False
    return error.status_code in {408, 409, 429} or error.status_code >= 500


def _batches(texts: Sequence[str]) -> Iterator[list[str]]:
    batch: list[str] = []
    total = 0
    for text in texts:
        tokens = count_tokens(text)
        if batch and (len(batch) >= MAX_BATCH_TEXTS or total + tokens > MAX_BATCH_TOKENS):
            yield batch
            batch, total = [], 0
        batch.append(text)
        total += tokens
    if batch:
        yield batch
