import json
from collections.abc import Callable

import httpx2
import openai
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.embeddings import openai as module
from app.embeddings.openai import OpenAIEmbeddings, UnconfiguredEmbeddings, build_embedder
from app.embeddings.provider import DIMENSIONS, EmbeddingError

Handler = Callable[[httpx2.Request], httpx2.Response]


def embedder(handler: Handler) -> OpenAIEmbeddings:
    client = openai.OpenAI(
        api_key="sk-secret",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )
    return OpenAIEmbeddings(client, "text-embedding-3-small")


def reply(request: httpx2.Request, *, drop: int = 0) -> httpx2.Response:
    """Answer in reverse order. The first number in each vector is the length of its text."""
    texts = json.loads(request.content)["input"]
    data = [
        {
            "object": "embedding",
            "index": index,
            "embedding": [float(len(text))] + [0.0] * (DIMENSIONS - 1),
        }
        for index, text in enumerate(texts)
    ]
    body = {
        "object": "list",
        "model": "text-embedding-3-small",
        "data": data[::-1][drop:],
        "usage": {"prompt_tokens": 1, "total_tokens": 1},
    }
    return httpx2.Response(200, json=body)


def test_batches_are_split_and_order_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    requests: list[dict[str, object]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        return reply(request)

    monkeypatch.setattr(module, "MAX_BATCH_TEXTS", 2)
    monkeypatch.setattr(module, "count_tokens", len)
    texts = ["a", "bb", "ccc", "dddd", "eeeee"]
    vectors = embedder(handler).embed(texts)
    assert [vector[0] for vector in vectors] == [1, 2, 3, 4, 5]
    assert [len(str(r["input"]).split(",")) for r in requests] == [2, 2, 1]
    assert requests[0]["model"] == "text-embedding-3-small"
    assert requests[0]["dimensions"] == DIMENSIONS


def test_batches_respect_the_token_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "MAX_BATCH_TOKENS", 5)
    monkeypatch.setattr(module, "count_tokens", len)
    assert list(module._batches(["aaa", "bb", "c", "dddddddd"])) == [
        ["aaa", "bb"],
        ["c"],
        ["d" * 8],
    ]


@pytest.mark.parametrize(
    ("status", "code", "temporary"),
    [
        (401, "invalid_api_key", False),
        (400, "invalid_request", False),
        (429, "rate_limit_exceeded", True),
        (429, "insufficient_quota", False),
        (500, None, True),
    ],
)
def test_api_errors_are_classified_without_leaking_the_key(
    status: int, code: str | None, temporary: bool
) -> None:
    def handler(_: httpx2.Request) -> httpx2.Response:
        error = {"message": "Incorrect API key: sk-secret", "code": code}
        return httpx2.Response(status, json={"error": error})

    with pytest.raises(EmbeddingError) as caught:
        embedder(handler).embed(["text"])
    assert caught.value.temporary is temporary
    assert "sk-secret" not in str(caught.value)
    assert caught.value.__cause__ is None


def test_lost_connection_is_temporary() -> None:
    def handler(_: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("no route")

    with pytest.raises(EmbeddingError) as caught:
        embedder(handler).embed(["text"])
    assert caught.value.temporary


def test_a_missing_vector_is_an_error() -> None:
    with pytest.raises(EmbeddingError, match="unexpected"):
        embedder(lambda request: reply(request, drop=1)).embed(["a", "b"])


def test_without_a_key_the_app_still_starts(unit_settings: Settings) -> None:
    fallback = build_embedder(unit_settings)
    assert isinstance(fallback, UnconfiguredEmbeddings)
    with pytest.raises(EmbeddingError, match="OPENAI_API_KEY"):
        fallback.embed(["text"])
    configured = unit_settings.model_copy(update={"openai_api_key": SecretStr("sk-secret")})
    assert isinstance(build_embedder(configured), OpenAIEmbeddings)
    assert "sk-secret" not in repr(configured)
