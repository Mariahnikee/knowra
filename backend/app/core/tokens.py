"""Token counting that matches OpenAI's text-embedding-3 models."""

from functools import lru_cache

import tiktoken


@lru_cache
def _encoding() -> tiktoken.Encoding:
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    # Documents may contain text that looks like a control token. It is still just text.
    return len(_encoding().encode(text, disallowed_special=()))
