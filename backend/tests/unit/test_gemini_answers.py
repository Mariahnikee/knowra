import json
from typing import Any

import httpx2
import pytest

from app.answers.gemini import GeminiAnswers
from app.answers.provider import AnswerError
from app.core.gemini import BASE_URL

SCHEMA = {"type": "object"}


def ask(response: httpx2.Response, requests: list[httpx2.Request] | None = None) -> str:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if requests is not None:
            requests.append(request)
        return response

    client = httpx2.Client(base_url=BASE_URL, transport=httpx2.MockTransport(handler))
    return GeminiAnswers(client, "gemini-4-hydrogen").generate("Rules", "Prompt", SCHEMA)


def reply(*parts: dict[str, Any], finish: str = "STOP") -> httpx2.Response:
    candidate = {"content": {"parts": list(parts)}, "finishReason": finish}
    return httpx2.Response(200, json={"candidates": [candidate]})


def test_request_separates_rules_from_content_and_offers_no_tools() -> None:
    requests: list[httpx2.Request] = []
    assert ask(reply({"text": '{"a":'}, {"text": "1}"}), requests) == '{"a":1}'
    assert requests[0].url.path == "/v1beta/models/gemini-4-hydrogen:generateContent"
    body = json.loads(requests[0].content)
    assert body["systemInstruction"] == {"parts": [{"text": "Rules"}]}
    assert body["contents"] == [{"role": "user", "parts": [{"text": "Prompt"}]}]
    assert body["generationConfig"]["responseFormat"]["text"]["schema"] == SCHEMA
    assert "tools" not in body


def test_daily_limit_is_told_apart_from_other_failures() -> None:
    quota = {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}
    body = {"error": {"details": [{"violations": [quota]}, {"retryDelay": "65916s"}]}}
    with pytest.raises(AnswerError) as caught:
        ask(httpx2.Response(429, json=body))
    assert caught.value.daily_limit
    with pytest.raises(AnswerError) as caught:
        ask(httpx2.Response(429, json={}))
    assert not caught.value.daily_limit


def test_the_models_thoughts_are_left_out() -> None:
    assert ask(reply({"text": "Hmm", "thought": True}, {"text": "{}"})) == "{}"


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        (reply({"text": "{"}, finish="MAX_TOKENS"), "MAX_TOKENS"),
        (
            httpx2.Response(200, json={"candidates": [{"finishReason": "SAFETY"}]}),
            "sent no answer|SAFETY",
        ),
        (
            httpx2.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}),
            "sent no answer",
        ),
        (httpx2.Response(503, json={"error": {"message": "my text"}}), "503"),
    ],
)
def test_unusable_replies_raise(response: httpx2.Response, reason: str) -> None:
    with pytest.raises(AnswerError, match=reason) as caught:
        ask(response)
    assert "my text" not in str(caught.value)
