"""Checks against the configured embedding service. Run with: pytest -m live"""

import math

import pytest

from app.core.config import get_settings
from app.embeddings.factory import build_embedder
from app.embeddings.provider import Passage, UnconfiguredEmbeddings

pytestmark = pytest.mark.live


def test_real_embeddings_capture_meaning() -> None:
    embedder = build_embedder(get_settings())
    assert not isinstance(embedder, UnconfiguredEmbeddings), "Set the API key in .env first."
    question = embedder.embed_query("How much holiday do employees get?")
    # The question and answer share no important words, so only meaning can link them.
    answer, unrelated = embedder.embed_documents(
        [
            Passage("Handbook", "Full-time staff receive 24 days of paid leave each year."),
            Passage("Handbook", "The printer on the second floor needs new toner."),
        ]
    )
    for vector in (question, answer, unrelated):
        assert math.isclose(math.hypot(*vector), 1, abs_tol=0.01), "vectors have length 1"
    assert math.sumprod(question, answer) > math.sumprod(question, unrelated) + 0.05
