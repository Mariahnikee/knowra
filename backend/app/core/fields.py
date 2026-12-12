"""Text field types shared by request schemas."""

from typing import Annotated

from pydantic import AfterValidator, StringConstraints


def _reject_null_characters(value: str) -> str:
    # PostgreSQL cannot store them, so they would otherwise surface as a server error.
    if "\x00" in value:
        raise ValueError("must not contain null characters")
    return value


_safe = AfterValidator(_reject_null_characters)

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100), _safe
]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500), _safe]
