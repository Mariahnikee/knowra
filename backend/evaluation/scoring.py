"""Scores computed from recorded results. Nothing here calls a service."""

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from evaluation.corpus import Case, Evidence, normalize

K_VALUES = (1, 3, 5, 8)


# Search


def evidence_ranks(pieces: int, passages: Sequence[dict[str, Any]]) -> list[int | None]:
    """For each piece of evidence, the 1-based rank of the first passage that holds it.

    Each recorded passage lists the numbers of the pieces of evidence it holds.
    """
    ranks: list[int | None] = []
    for number in range(pieces):
        found = [rank for rank, p in enumerate(passages, 1) if number in p["evidence"]]
        ranks.append(found[0] if found else None)
    return ranks


def recall_at(ranks: Sequence[int | None], k: int) -> float:
    """The share of the evidence found in the first k passages."""
    return sum(1 for rank in ranks if rank is not None and rank <= k) / len(ranks)


def reciprocal_rank(ranks: Sequence[int | None]) -> float:
    found = [rank for rank in ranks if rank is not None]
    return 1 / min(found) if found else 0.0


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else math.nan


# Answers


@dataclass(frozen=True)
class AnswerScore:
    abstained: bool
    # All required facts present and nothing forbidden. For a question the documents do not
    # answer, this means it was declined.
    correct: bool
    missing_facts: list[str]
    forbidden_found: list[str]
    # Set when the question is only partly covered: whether the answer said so.
    flagged_incomplete: bool | None
    citations: int
    citations_at_expected_source: int
    evidence_cited: int


def _has(text: str, phrase: str) -> bool:
    # Whole words for short numbers, so that "25" is not found inside "250".
    pattern = r"(?<![\w.,])" + re.escape(normalize(phrase)) + r"(?![\w])"
    return re.search(pattern, normalize(text)) is not None


def _overlaps(quote: str, evidence: str) -> bool:
    quote, evidence = normalize(quote), normalize(evidence)
    if quote in evidence or evidence in quote:
        return True
    words = evidence.split()
    # Four words in a row in common is more than chance in these documents.
    return any(" ".join(words[i : i + 4]) in quote for i in range(len(words) - 3))


def _same_source(citation: dict[str, Any], evidence: Evidence) -> bool:
    return bool(citation["document"] == evidence.document and citation["page"] == evidence.page)


def score_answer(case: Case, answer: dict[str, Any]) -> AnswerScore:
    claims = answer["claims"]
    text = " ".join(claim["text"] for claim in claims)
    citations = [citation for claim in claims for citation in claim["citations"]]
    abstained = not claims
    missing = [group[0] for group in case.facts if not any(_has(text, f) for f in group)]
    forbidden = [phrase for phrase in case.forbidden if _has(text, phrase)]
    # For a question the documents do not answer, declining is the correct answer.
    correct = not (abstained or missing or forbidden) if case.answerable else abstained
    at_source = sum(1 for c in citations if any(_same_source(c, e) for e in case.evidence))
    cited = sum(
        1
        for evidence in case.evidence
        if any(
            _same_source(c, evidence) and _overlaps(c["quote"], evidence.text) for c in citations
        )
    )
    return AnswerScore(
        abstained=abstained,
        correct=correct,
        missing_facts=missing,
        forbidden_found=forbidden,
        flagged_incomplete=None if case.complete else not answer["complete"],
        citations=len(citations),
        citations_at_expected_source=at_source,
        evidence_cited=cited,
    )


def proportion(hits: int, total: int) -> str:
    """A share with its counts, and a 95% Wilson interval, since the samples are small."""
    if total == 0:
        return "no cases"
    share = hits / total
    z = 1.96
    centre = (share + z * z / (2 * total)) / (1 + z * z / total)
    spread = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total))
    spread /= 1 + z * z / total
    low, high = max(0.0, centre - spread), min(1.0, centre + spread)
    return f"{hits}/{total} ({share:.0%}, 95% CI {low:.0%} to {high:.0%})"
