"""Embeddings from the Google Gemini API, which has a free tier."""

import logging
import re
import time
from collections.abc import Callable, Sequence
from typing import Any

import httpx2

from app.core.tokens import count_tokens
from app.embeddings.provider import (
    DIMENSIONS,
    EmbeddingError,
    Passage,
    batches,
    check_vectors,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/"
DEFAULT_MODEL = "gemini-embedding-2"
# Small, so that one request never uses up the free tier's allowance for a minute.
MAX_BATCH_TEXTS = 20
MAX_BATCH_TOKENS = 10_000
TIMEOUT_SECONDS = 30.0
# The total pause for one document. It must stay well inside the worker's 10-minute lease.
MAX_WAIT_SECONDS = 300.0
DEFAULT_WAIT_SECONDS = 20.0


class _RateLimitedError(EmbeddingError):
    def __init__(self, wait_seconds: float) -> None:
        super().__init__("Gemini's limit for each minute was reached", temporary=True)
        self.wait_seconds = wait_seconds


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
                except _RateLimitedError as exc:
                    if waited + exc.wait_seconds > MAX_WAIT_SECONDS:
                        raise
                    logger.info("Waiting %.0f s for Gemini's rate limit", exc.wait_seconds)
                    self._sleep(exc.wait_seconds)
                    waited += exc.wait_seconds
        return vectors

    def embed_query(self, query: str) -> list[float]:
        return self._embed([f"task: search result | query: {query}"])[0]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        requests = [
            {
                "model": f"models/{self.model}",
                "content": {"parts": [{"text": text}]},
                "outputDimensionality": DIMENSIONS,
            }
            for text in texts
        ]
        try:
            response = self._client.post(
                f"models/{self.model}:batchEmbedContents", json={"requests": requests}
            )
        except httpx2.HTTPError as exc:
            raise EmbeddingError(
                f"Gemini could not be reached ({type(exc).__name__})", temporary=True
            ) from None
        if response.status_code != 200:
            raise _error(response)
        try:
            vectors = [item["values"] for item in response.json()["embeddings"]]
        except (ValueError, KeyError, TypeError):
            vectors = []
        return check_vectors(vectors, len(texts))


def build_client(api_key: str) -> httpx2.Client:
    # The key goes in a header, because addresses are often written to logs.
    return httpx2.Client(
        base_url=BASE_URL, headers={"x-goog-api-key": api_key}, timeout=TIMEOUT_SECONDS
    )


def _error(response: httpx2.Response) -> EmbeddingError:
    """Describe a failure using only Google's fixed codes, never its free-text message."""
    status = response.status_code
    details = _details(response)
    if status == 429:
        violations = [v for detail in details for v in detail.get("violations", [])]
        if any("PerDay" in str(violation.get("quotaId")) for violation in violations):
            # It resets at midnight Pacific time, so trying again in a minute is pointless.
            return EmbeddingError("Gemini's limit for the day was reached", temporary=False)
        delays = [str(detail["retryDelay"]) for detail in details if "retryDelay" in detail]
        return _RateLimitedError(_seconds(delays[0]) if delays else DEFAULT_WAIT_SECONDS)
    reason = next((str(d["reason"]) for d in details if "reason" in d), "no reason given")
    return EmbeddingError(
        f"Gemini returned {status} ({reason})", temporary=status == 408 or status >= 500
    )


def _details(response: httpx2.Response) -> list[dict[str, Any]]:
    try:
        details = response.json()["error"]["details"]
    except (ValueError, KeyError, TypeError):
        return []
    return [detail for detail in details if isinstance(detail, dict)]


def _seconds(delay: str) -> float:
    """Read a delay such as "34.07s", adding a second because it is only an estimate."""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)s", delay)
    return float(match[1]) + 1 if match else DEFAULT_WAIT_SECONDS
