"""Checking a model's quotes against the passages it was given.

A quote is accepted only if it really appears in the passage, and what people see is the document's
own text, not the model's copy of it. A claim left without an accepted quote is dropped.

This proves that a quote is real and where it is. It cannot prove that the claim follows from it.
That is measured by the evaluation instead.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from app.answers.prompt import Draft, Quote
from app.retrieval.retriever import RetrievedPassage

MAX_CLAIMS = 12
MAX_CLAIM_CHARACTERS = 1500
MAX_QUOTES_PER_CLAIM = 4

# Characters that models often swap for a lookalike. Each pair has the same length, so positions
# in the text stay correct.
_LOOKALIKES = str.maketrans(
    {
        "\N{LEFT SINGLE QUOTATION MARK}": "'",
        "\N{RIGHT SINGLE QUOTATION MARK}": "'",
        "\N{LEFT DOUBLE QUOTATION MARK}": '"',
        "\N{RIGHT DOUBLE QUOTATION MARK}": '"',
        "\N{EN DASH}": "-",
        "\N{EM DASH}": "-",
        "\N{NON-BREAKING HYPHEN}": "-",
    }
)


@dataclass(frozen=True)
class Citation:
    passage: RetrievedPassage
    quote: str
    # Where the quote starts in the whole document, which gives its exact page.
    offset: int


@dataclass(frozen=True)
class Claim:
    text: str
    citations: list[Citation]


@dataclass(frozen=True)
class CheckedAnswer:
    claims: list[Claim]
    complete: bool
    rejected_quotes: int


def check(draft: Draft, passages: Mapping[str, RetrievedPassage]) -> CheckedAnswer:
    claims: list[Claim] = []
    rejected = 0
    for item in draft.claims[:MAX_CLAIMS]:
        found: list[Citation] = []
        for quote in item.quotes[:MAX_QUOTES_PER_CLAIM]:
            citation = _locate(quote, passages)
            if citation is None:
                rejected += 1
            elif citation not in found:
                found.append(citation)
        text = item.text.strip()
        if text and found and len(text) <= MAX_CLAIM_CHARACTERS:
            claims.append(Claim(text, found))
    # Dropping a claim leaves a gap, so the answer can no longer be called complete.
    complete = draft.complete and len(claims) == len(draft.claims)
    return CheckedAnswer(claims, complete, rejected)


def _locate(quote: Quote, passages: Mapping[str, RetrievedPassage]) -> Citation | None:
    passage = passages.get(quote.passage)
    words = quote.quote.translate(_LOOKALIKES).split()
    # A single word appears almost anywhere, so finding it proves nothing.
    if passage is None or len(words) < 2:
        return None
    # Line breaks in the document may become spaces in the quote. Whole words only, so that
    # "4 days" is not found inside "24 days".
    pattern = r"(?<!\w)" + r"\s+".join(re.escape(word) for word in words) + r"(?!\w)"
    match = re.search(pattern, passage.text.translate(_LOOKALIKES))
    if match is None:
        return None
    return Citation(
        passage, passage.text[match.start() : match.end()], passage.start_offset + match.start()
    )
