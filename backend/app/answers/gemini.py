"""Answers from the Google Gemini API."""

from typing import Any

import httpx2

from app.answers.provider import AnswerError, AnswerModel, UnconfiguredAnswers
from app.core.config import Settings
from app.core.gemini import GeminiError, build_client, post

# With the searches before it, shorter than nginx waits, so the API can explain a timeout itself.
TIMEOUT_SECONDS = 50.0


class GeminiAnswers:
    def __init__(self, client: httpx2.Client, model: str) -> None:
        self._client = client
        self.model = model

    def generate(self, instructions: str, prompt: str, schema: dict[str, Any]) -> str:
        # No tools are offered, so nothing written in a document can trigger an action.
        # This method keeps no copy at Google for later use, unlike the newer Interactions API.
        body = {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": schema}},
                # Finding and quoting a passage needs little reasoning, and people are waiting.
                "thinkingConfig": {"thinkingLevel": "low"},
            },
        }
        try:
            reply = post(self._client, f"models/{self.model}:generateContent", body)
        except GeminiError as exc:
            raise AnswerError(str(exc), daily_limit=exc.daily_limit) from None
        try:
            candidate = reply["candidates"][0]
            finish = candidate["finishReason"]
            parts = candidate["content"]["parts"] if finish == "STOP" else []
            text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
        except (KeyError, IndexError, TypeError, AttributeError):
            raise AnswerError("Gemini sent no answer") from None
        if finish != "STOP":
            raise AnswerError(f"Gemini stopped early ({finish})")
        return text


def build_answer_model(settings: Settings) -> AnswerModel:
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        return UnconfiguredAnswers(settings.answer_model)
    return GeminiAnswers(build_client(key, TIMEOUT_SECONDS), settings.answer_model)
