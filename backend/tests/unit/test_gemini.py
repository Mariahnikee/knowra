import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from app.core.gemini import BASE_URL
from app.embeddings import gemini
from app.embeddings.gemini import GeminiEmbeddings
from app.embeddings.provider import DIMENSIONS, EmbeddingError, Passage

Handler = Callable[[httpx2.Request], httpx2.Response]
PER_MINUTE = "EmbedContentRequestsPerMinutePerProjectPerModel-FreeTier"
PER_DAY = "EmbedContentRequestsPerDayPerProjectPerModel-FreeTier"


def embedder(handler: Handler, waits: list[float] | None = None) -> GeminiEmbeddings:
    client = httpx2.Client(
        base_url=BASE_URL,
        headers={"x-goog-api-key": "g-secret"},
        transport=httpx2.MockTransport(handler),
    )
    return GeminiEmbeddings(client, "gemini-embedding-2", sleep=(waits or []).append)


def texts_in(request: httpx2.Request) -> list[str]:
    return [r["content"]["parts"][0]["text"] for r in json.loads(request.content)["requests"]]


def reply(request: httpx2.Request) -> httpx2.Response:
    """The first number in each vector is the length of its text."""
    vectors = [[float(len(text))] + [0.0] * (DIMENSIONS - 1) for text in texts_in(request)]
    return httpx2.Response(200, json={"embeddings": [{"values": v} for v in vectors]})


def failure(status: int, *details: dict[str, Any]) -> httpx2.Response:
    error = {"code": status, "message": "Bad key g-secret for my text", "details": list(details)}
    return httpx2.Response(status, json={"error": error})


def limited(quota: str, delay: str = "34.5s") -> httpx2.Response:
    return failure(429, {"violations": [{"quotaId": quota}]}, {"retryDelay": delay})


def passages(count: int) -> list[Passage]:
    return [Passage("T", "x" * length) for length in range(1, count + 1)]


def test_requests_use_the_documented_format() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return reply(request)

    service = embedder(handler)
    service.embed_documents([Passage("Leave policy", "24 days.")])
    service.embed_query("How much leave?")
    document, query = requests
    assert str(document.url) == (
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2"
        ":batchEmbedContents"
    )
    assert document.headers["x-goog-api-key"] == "g-secret"
    assert json.loads(document.content)["requests"] == [
        {
            "model": "models/gemini-embedding-2",
            "content": {"parts": [{"text": "title: Leave policy | text: 24 days."}]},
            "outputDimensionality": DIMENSIONS,
        }
    ]
    assert texts_in(query) == ["task: search result | query: How much leave?"]


def test_large_documents_are_split_in_order() -> None:
    sizes: list[int] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sizes.append(len(texts_in(request)))
        return reply(request)

    vectors = embedder(handler).embed_documents(passages(45))
    assert sizes == [20, 20, 5]
    lengths = [vector[0] for vector in vectors]
    assert lengths == sorted(lengths)
    assert len(set(lengths)) == 45


def test_indexing_waits_for_the_minute_limit_and_continues() -> None:
    calls: list[int] = []
    waits: list[float] = [0.0]

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(len(texts_in(request)))
        return limited(PER_MINUTE) if len(calls) == 2 else reply(request)

    assert len(embedder(handler, waits).embed_documents(passages(25))) == 25
    assert waits[1:] == [35.5]
    assert calls == [20, 5, 5], "only the refused batch is sent again"


def test_indexing_gives_up_before_the_worker_loses_its_lease() -> None:
    waits: list[float] = [0.0]
    with pytest.raises(EmbeddingError) as caught:
        embedder(lambda _: limited(PER_MINUTE, "90s"), waits).embed_documents(passages(1))
    assert caught.value.temporary
    assert sum(waits) <= gemini.MAX_WAIT_SECONDS


def test_a_search_never_waits() -> None:
    waits: list[float] = [0.0]
    with pytest.raises(EmbeddingError):
        embedder(lambda _: limited(PER_MINUTE), waits).embed_query("leave")
    assert waits == [0.0]


def test_the_daily_limit_is_not_retried() -> None:
    with pytest.raises(EmbeddingError, match="day") as caught:
        embedder(lambda _: limited(PER_DAY)).embed_documents(passages(1))
    assert not caught.value.temporary
    assert caught.value.daily_limit


@pytest.mark.parametrize(
    ("status", "reason", "temporary"),
    [
        (400, "API_KEY_INVALID", False),
        (403, "FREE_TIER_VERIFICATION_REQUIRED", False),
        (503, "OVERLOADED", True),
    ],
)
def test_errors_give_the_reason_but_not_the_message(
    status: int, reason: str, temporary: bool
) -> None:
    with pytest.raises(EmbeddingError, match=reason) as caught:
        embedder(lambda _: failure(status, {"reason": reason})).embed_query("text")
    assert caught.value.temporary is temporary
    assert "g-secret" not in str(caught.value)
    assert "my text" not in str(caught.value)


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(502, text="<html>Bad gateway</html>"),
        httpx2.Response(200, text="not JSON"),
        httpx2.Response(200, json={"embeddings": []}),
        httpx2.Response(200, json={"embeddings": [{"values": [0.1]}]}),
    ],
)
def test_broken_replies_are_temporary_errors(response: httpx2.Response) -> None:
    with pytest.raises(EmbeddingError) as caught:
        embedder(lambda _: response).embed_query("text")
    assert caught.value.temporary


def test_lost_connection_is_temporary() -> None:
    def handler(_: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("no route")

    with pytest.raises(EmbeddingError) as caught:
        embedder(handler).embed_query("text")
    assert caught.value.temporary
