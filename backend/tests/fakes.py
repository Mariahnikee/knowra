import hashlib
import json
import math
import re
from collections.abc import Callable, Sequence
from typing import Any

from app.answers.provider import AnswerError
from app.embeddings.provider import DIMENSIONS, EmbeddingError, Passage


class FakeEmbeddings:
    """Deterministic vectors where texts that share words are similar.

    It knows nothing about meaning. Tests that use it show that search is wired up correctly, not
    that it is good. Quality is measured with the real model.
    """

    min_similarity = 0.2

    def __init__(self, model: str = "fake") -> None:
        self.model = model
        self.error: EmbeddingError | None = None
        self.received: list[str] = []

    def embed_documents(self, passages: Sequence[Passage]) -> list[list[float]]:
        return self._embed([f"{passage.title} {passage.text}" for passage in passages])

    def embed_query(self, query: str) -> list[float]:
        return self._embed([query])[0]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        if self.error:
            raise self.error
        self.received.extend(texts)
        return [self._vector(text) for text in texts]

    @staticmethod
    def _vector(text: str) -> list[float]:
        vector = [0.0] * DIMENSIONS
        for word in re.findall(r"\w+", text.lower()):
            digest = hashlib.sha256(word.encode()).digest()
            vector[int.from_bytes(digest[:4]) % DIMENSIONS] += 1.0
        length = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / length for value in vector]


def claim(text: str, passage: str, quote: str) -> dict[str, Any]:
    return {"text": text, "quotes": [{"passage": passage, "quote": quote}]}


class FakeAnswers:
    """Stands in for the language model. Tests set what it replies."""

    model = "fake-model"

    def __init__(self) -> None:
        self.claims: list[dict[str, Any]] = []
        self.complete = True
        self.raw: str | None = None
        self.error: AnswerError | None = None
        self.prompts: list[dict[str, Any]] = []
        # Runs while the answer is being written.
        self.meanwhile: Callable[[], object] | None = None

    def generate(self, instructions: str, prompt: str, schema: dict[str, Any]) -> str:
        self.prompts.append(json.loads(prompt))
        if self.meanwhile:
            self.meanwhile()
        if self.error:
            raise self.error
        return self.raw or json.dumps({"claims": self.claims, "complete": self.complete})
