import hashlib
import math
import re
from collections.abc import Sequence

from app.embeddings.provider import DIMENSIONS, EmbeddingError, Passage


class FakeEmbeddings:
    """Deterministic vectors where texts that share words are similar.

    It knows nothing about meaning. Tests that use it show that search is wired up correctly, not
    that it is good. Quality is measured with the real model.
    """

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
