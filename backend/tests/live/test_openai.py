"""Checks against the real OpenAI API. Run with: pytest -m live"""

import math

import pytest

from app.core.config import get_settings
from app.embeddings.openai import OpenAIEmbeddings, build_embedder

pytestmark = pytest.mark.live


def test_real_embeddings_capture_meaning() -> None:
    embedder = build_embedder(get_settings())
    assert isinstance(embedder, OpenAIEmbeddings), "Set OPENAI_API_KEY in .env first."
    question, answer, unrelated = embedder.embed(
        [
            "How much holiday do employees get?",
            "Full-time staff receive 24 days of paid leave each year.",
            "The printer on the second floor needs new toner.",
        ]
    )
    # The question and answer share no important words, so only meaning can link them.
    assert math.sumprod(question, answer) > math.sumprod(question, unrelated) + 0.1
