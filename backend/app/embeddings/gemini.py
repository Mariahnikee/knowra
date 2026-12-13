"""Embeddings from the Google Gemini API, which has a free tier."""

import logging
import time
from collections.abc import Callable, Sequence

import httpx2

from app.core.gemini import GeminiError, post
from app.core.tokens import count_tokens
from app.embeddings.provider import (
    DIMENSIONS,
    EmbeddingError,
    Passage,
    batches,
    check_vectors,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-embedding-2"
# Small, so that one request never uses up the free tier's allowance for a minute.
MAX_BATCH_TEXTS = 20
MAX_BATCH_TOKENS = 10_000
TIMEOUT_SECONDS = 30.0
# The total pause for one document. It must stay well inside the worker's 10-minute lease.
MAX_WAIT_SECONDS = 300.0


class GeminiEmbeddings:
    def __init__(
        self, client: httpx2.Client, model: str, sleep: Callable[[float], None] = time.sleep
    ) -> None:
        self._client = client
        self._sleep = sleep
        self.model = model

    # The wording of both formats is the one Google documents for this model.
    def embed_documents(self, passages: Sequence[Passage]) -> list[list[float]]:
        texts = [f"title: {passage.title} | text: {passage.text}" for passage in passages]
        vectors: list[list[float]] = []
        waited = 0.0
        for group in batches(
            texts, count_tokens, max_texts=MAX_BATCH_TEXTS, max_tokens=MAX_BATCH_TOKENS
        ):
            while True:
                try:
                    vectors += self._embed(group)
                    break
                except GeminiError as exc:
                    wait = exc.wait_seconds
                    if wait is None or waited + wait > MAX_WAIT_SECONDS:
                        raise EmbeddingError(str(exc), temporary=exc.temporary) from None
                    logger.info("Waiting %.0f s for Gemini's rate limit", wait)
                    self._sleep(wait)
                    waited += wait
        return vectors

    def embed_query(self, query: str) -> list[float]:
        try:
            return self._embed([f"task: search result | query: {query}"])[0]
        except GeminiError as exc:
            raise EmbeddingError(str(exc), temporary=exc.temporary) from None

    def _embed(self, texts: list[str]) -> list[list[float]]:
        requests = [
            {
                "model": f"models/{self.model}",
                "content": {"parts": [{"text": text}]},
                "outputDimensionality": DIMENSIONS,
            }
            for text in texts
        ]
        reply = post(
            self._client, f"models/{self.model}:batchEmbedContents", {"requests": requests}
        )
        try:
            vectors = [item["values"] for item in reply["embeddings"]]
        except (KeyError, TypeError):
            vectors = []
        return check_vectors(vectors, len(texts))
