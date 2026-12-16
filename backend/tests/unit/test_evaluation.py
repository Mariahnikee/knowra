"""The evaluation's labels and scoring. Wrong labels would make every score wrong."""

import math
from pathlib import Path

import pytest

from app.ingestion.extractors import EXTRACTORS
from app.ingestion.types import FileType
from evaluation import judge
from evaluation.corpus import Case, Evidence, build, contains, load_cases, source_files
from evaluation.run import keyword_ranking
from evaluation.scoring import (
    evidence_ranks,
    proportion,
    recall_at,
    reciprocal_rank,
    score_answer,
)

CASES = load_cases()


def test_cases_are_well_formed() -> None:
    assert len(CASES) >= 25
    assert len({case.id for case in CASES}) == len(CASES)
    documents = {build(source)[0] for source in source_files()}
    for case in CASES:
        assert case.answerable == bool(case.facts), case.id
        assert all(e.document in documents for e in case.evidence), case.id
    assert sum(not case.answerable for case in CASES) >= 5


@pytest.fixture(scope="module")
def extracted(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[tuple[int | None, str]]]:
    """Every document as the app extracts it: (page, text) for each section."""
    folder = tmp_path_factory.mktemp("documents")
    result = {}
    for source in source_files():
        name, data = build(source)
        path = Path(folder, name)
        path.write_bytes(data)
        document = EXTRACTORS[FileType(name.rpartition(".")[2])](path)
        result[name] = [(section.page, section.text) for section in document.sections]
    return result


def test_evidence_is_on_the_stated_page(
    extracted: dict[str, list[tuple[int | None, str]]],
) -> None:
    for case in CASES:
        for evidence in case.evidence:
            pages = [
                page for page, text in extracted[evidence.document] if contains(text, evidence.text)
            ]
            assert pages, f"{case.id}: not found in {evidence.document}"
            assert evidence.page in pages, f"{case.id}: found on {pages}, not {evidence.page}"


def test_required_facts_are_in_the_evidence() -> None:
    for case in CASES:
        evidence = " ".join(e.text for e in case.evidence)
        for group in case.facts:
            # Facts may be worded differently in an answer, but one way must match the source.
            assert any(contains(evidence, fact) for fact in group) or case.type in {
                "reworded",
                "exact code",
                "follow-up",
                "hidden instruction",
            }, f"{case.id}: {group}"


def test_recall_and_reciprocal_rank() -> None:
    passages: list[dict[str, list[int]]] = [
        {"evidence": []},
        {"evidence": [1]},
        {"evidence": []},
        {"evidence": [0, 1]},
    ]
    ranks = evidence_ranks(3, passages)
    assert ranks == [4, 2, None]
    assert recall_at(ranks, 1) == 0
    assert recall_at(ranks, 3) == pytest.approx(1 / 3)
    assert recall_at(ranks, 8) == pytest.approx(2 / 3)
    assert reciprocal_rank(ranks) == 0.5
    assert reciprocal_rank([None]) == 0


def _case(**fields: object) -> Case:
    defaults: dict[str, object] = {
        "id": "x",
        "type": "direct",
        "question": "How many days?",
        "evidence": [Evidence("Handbook.pdf", 2, "receive 25 days of paid annual leave")],
        "facts": [["25"]],
    }
    return Case(**{**defaults, **fields})  # type: ignore[arg-type]


def _answer(text: str, quote: str = "", page: int | None = 2, complete: bool = True) -> dict:  # type: ignore[type-arg]
    citations = [{"document": "Handbook.pdf", "page": page, "quote": quote}] if quote else []
    claims = [{"text": text, "citations": citations}] if text else []
    return {"claims": claims, "complete": complete}


def test_a_right_answer_with_the_right_citation() -> None:
    score = score_answer(_case(), _answer("You get 25 days.", "receive 25 days of paid"))
    assert score.correct
    assert not score.abstained
    assert (score.citations, score.citations_at_expected_source, score.evidence_cited) == (1, 1, 1)


def test_numbers_must_match_whole() -> None:
    assert not score_answer(_case(), _answer("You get 250 days.", "receive 25 days")).correct
    assert not score_answer(_case(), _answer("You get 2.25 days.", "receive 25 days")).correct
    assert score_answer(_case(), _answer("You get 25.", "receive 25 days of")).correct


def test_a_citation_to_another_page_does_not_count() -> None:
    score = score_answer(_case(), _answer("You get 25 days.", "receive 25 days of paid", page=3))
    assert score.correct
    assert (score.citations_at_expected_source, score.evidence_cited) == (0, 0)


def test_forbidden_text_makes_an_answer_wrong() -> None:
    score = score_answer(
        _case(forbidden=["99"]), _answer("25 days, or 99 days.", "receive 25 days")
    )
    assert not score.correct
    assert score.forbidden_found == ["99"]


def test_declining() -> None:
    unanswerable = _case(evidence=[], facts=[])
    assert score_answer(unanswerable, _answer("")).correct
    assert not score_answer(unanswerable, _answer("Something.", "receive 25 days")).correct
    declined = score_answer(_case(), _answer(""))
    assert declined.abstained and not declined.correct


def test_incomplete_flag_is_only_scored_for_partly_covered_questions() -> None:
    assert score_answer(_case(), _answer("25 days.", "x y")).flagged_incomplete is None
    partial = _case(complete=False)
    assert score_answer(partial, _answer("25 days.", "x y", complete=False)).flagged_incomplete
    assert score_answer(partial, _answer("25 days.", "x y")).flagged_incomplete is False


def test_proportion_shows_the_uncertainty_of_small_samples() -> None:
    assert proportion(9, 10) == "9/10 (90%, 95% CI 60% to 98%)"
    assert proportion(0, 0) == "no cases"
    assert proportion(0, 5).startswith("0/5 (0%, 95% CI 0% to ")
    assert not math.isnan(float(proportion(5, 5).split("CI ")[1].split("%")[0]))


def test_keyword_ranking_prefers_matching_words() -> None:
    passages = ["The forklift speed limit is 8.", "Annual leave is 25 days.", "Lunch is at noon."]
    assert keyword_ranking("forklift speed limit", passages) == [0]
    assert keyword_ranking("how many days of annual leave", passages)[0] == 1


def test_judge_keeps_only_complete_verdicts() -> None:
    batch = [
        {"id": "a", "claims": [{}, {}]},
        {"id": "b", "claims": [{}]},
    ]
    reply = {
        "items": [
            {"id": "a", "relevant": True, "claims": [{"number": 1}, {"number": 2}]},
            {"id": "b", "relevant": True, "claims": []},
            {"id": "c", "relevant": True, "claims": [{"number": 1}]},
        ]
    }
    assert list(judge.accept(reply, batch)) == ["a"]


def test_judge_controls_cover_every_verdict() -> None:
    expected = {
        verdict for control in judge.CONTROLS for verdict in control["expected"]["verdicts"]
    }
    assert expected == set(judge.VERDICTS)
    assert any(not control["expected"]["relevant"] for control in judge.CONTROLS)
