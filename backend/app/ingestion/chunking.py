"""Split a document into overlapping passages sized in tokens.

Sentences are packed into a chunk until it is full, so passages read naturally. Only a sentence that
is too big on its own is cut further. A chunk also ends early at a heading once it is half full,
which keeps separate topics apart. Every chunk is an exact slice of the document text, so a quote
found in a chunk can be traced back to its page.
"""

import re
from bisect import bisect_right
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import lru_cache

import tiktoken

from app.ingestion.types import ExtractedDocument

CountTokens = Callable[[str], int]
Span = tuple[int, int]

_PARAGRAPH_BREAK = re.compile(r"\n\n")
_SENTENCE_BREAK = re.compile(
    r"(?<=[.!?])[\"'\N{RIGHT DOUBLE QUOTATION MARK}\N{RIGHT SINGLE QUOTATION MARK})\]]*\s+"
)
_LINE_BREAK = re.compile(r"\n")
_WORD_BREAK = re.compile(r"\s+")


@dataclass(frozen=True)
class Chunk:
    text: str
    start: int
    end: int
    token_count: int
    page_start: int | None
    page_end: int | None
    heading: str | None


@lru_cache
def _encoding() -> tiktoken.Encoding:
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Count tokens as OpenAI's text-embedding-3 models do."""
    # Documents may contain text that looks like a control token. It is still just text.
    return len(_encoding().encode(text, disallowed_special=()))


def _split(text: str, span: Span, pattern: re.Pattern[str]) -> Iterator[Span]:
    start, end = span
    for match in pattern.finditer(text, start, end):
        if match.start() > start:
            yield start, match.start()
        start = match.end()
    if start < end:
        yield start, end


def _sentences(text: str, span: Span) -> Iterator[Span]:
    for start, end in _split(text, span, _PARAGRAPH_BREAK):
        previous = start
        for match in _SENTENCE_BREAK.finditer(text, start, end):
            # Closing quotes and brackets stay with the sentence they end.
            stop = match.start() + len(match.group().rstrip())
            yield previous, stop
            previous = match.end()
        if previous < end:
            yield previous, end


def _fit(text: str, span: Span, limit: int, count: CountTokens) -> Iterator[Span]:
    """Yield the span whole if it fits, or the largest natural pieces that do."""
    start, end = span
    if count(text[start:end]) <= limit:
        yield span
        return
    for pattern in (_LINE_BREAK, _WORD_BREAK):
        pieces = list(_split(text, span, pattern))
        if len(pieces) > 1:
            for piece in pieces:
                yield from _fit(text, piece, limit, count)
            return
    middle = (start + end) // 2
    yield from _fit(text, (start, middle), limit, count)
    yield from _fit(text, (middle, end), limit, count)


def chunk_document(
    document: ExtractedDocument,
    *,
    size: int,
    overlap: int,
    count: CountTokens = count_tokens,
) -> list[Chunk]:
    if not 0 <= overlap < size:
        raise ValueError("Chunk overlap must be at least 0 and smaller than the chunk size.")

    text = document.text
    starts = document.section_starts

    def build(first: int, last: int) -> Chunk:
        opening = document.sections[bisect_right(starts, first) - 1]
        closing = document.sections[bisect_right(starts, last - 1) - 1]
        passage = text[first:last]
        return Chunk(
            text=passage,
            start=first,
            end=last,
            token_count=count(passage),
            page_start=opening.page,
            page_end=closing.page,
            heading=opening.heading,
        )

    chunks: list[Chunk] = []
    current: list[tuple[Span, int]] = []
    total = 0
    previous_end = 0

    def flush() -> None:
        chunks.append(build(current[0][0][0], current[-1][0][1]))

    for section, section_start in zip(document.sections, starts, strict=True):
        if section.heading and total >= size / 2:
            flush()
            current, total = [], 0
        section_span = (section_start, section_start + len(section.text))
        for sentence in _sentences(text, section_span):
            for unit in _fit(text, sentence, size, count):
                # Includes the gap before the unit, so a full chunk stays within its size.
                tokens = count(text[previous_end : unit[1]])
                previous_end = unit[1]
                if current and total + tokens > size:
                    flush()
                    current = _tail(current, min(overlap, size - tokens))
                    total = sum(item[1] for item in current)
                current.append((unit, tokens))
                total += tokens
    if current:
        flush()
    return chunks


def _tail(units: list[tuple[Span, int]], limit: int) -> list[tuple[Span, int]]:
    """The last whole units that fit in the limit, to repeat at the start of the next chunk."""
    kept, total = len(units), 0
    while kept > 1 and total + units[kept - 1][1] <= limit:
        kept -= 1
        total += units[kept][1]
    return units[kept:]
