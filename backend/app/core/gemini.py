"""Calling the Google Gemini API, shared by embeddings and answers."""

import re
from typing import Any

import httpx2

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/"
DEFAULT_WAIT_SECONDS = 20.0


class GeminiError(Exception):
    """A failed request. The message holds only fixed codes, never a key or document text."""

    def __init__(
        self,
        reason: str,
        *,
        temporary: bool,
        wait_seconds: float | None = None,
        daily_limit: bool = False,
    ) -> None:
        super().__init__(reason)
        self.temporary = temporary
        # Set when the limit for each minute was reached.
        self.wait_seconds = wait_seconds
        self.daily_limit = daily_limit


def build_client(api_key: str, timeout_seconds: float) -> httpx2.Client:
    # The key goes in a header, because addresses are often written to logs.
    return httpx2.Client(
        base_url=BASE_URL, headers={"x-goog-api-key": api_key}, timeout=timeout_seconds
    )


def post(client: httpx2.Client, path: str, body: dict[str, Any]) -> dict[str, Any]:
    try:
        response = client.post(path, json=body)
    except httpx2.HTTPError as exc:
        raise GeminiError(
            f"Gemini could not be reached ({type(exc).__name__})", temporary=True
        ) from None
    if response.status_code != 200:
        raise _error(response)
    try:
        result = response.json()
    except ValueError:
        result = None
    if not isinstance(result, dict):
        raise GeminiError("Gemini sent an unexpected reply", temporary=True)
    return result


def _error(response: httpx2.Response) -> GeminiError:
    status = response.status_code
    details = _details(response)
    if status == 429:
        violations = [v for detail in details for v in detail.get("violations", [])]
        if any("PerDay" in str(violation.get("quotaId")) for violation in violations):
            # It resets at midnight Pacific time, so trying again in a minute is pointless.
            return GeminiError(
                "Gemini's limit for the day was reached", temporary=False, daily_limit=True
            )
        delays = [str(detail["retryDelay"]) for detail in details if "retryDelay" in detail]
        wait = _seconds(delays[0]) if delays else DEFAULT_WAIT_SECONDS
        return GeminiError(
            "Gemini's limit for each minute was reached", temporary=True, wait_seconds=wait
        )
    reason = next((str(d["reason"]) for d in details if "reason" in d), "no reason given")
    return GeminiError(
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
