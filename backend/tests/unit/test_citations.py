import uuid

import pytest

from app.answers.citations import check
from app.answers.prompt import Draft, DraftClaim, Quote
from app.retrieval.retriever import RetrievedPassage

TEXT = "Staff receive 24 days of\npaid leave. It\N{RIGHT SINGLE QUOTATION MARK}s agreed yearly."


def passage(text: str = TEXT) -> RetrievedPassage:
    return RetrievedPassage(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        filename="a.txt",
        position=0,
        start_offset=100,
        page_start=None,
        page_end=None,
        heading=None,
        text=text,
        similarity=0.5,
    )


def draft(*quotes: tuple[str, str], complete: bool = True) -> Draft:
    claim = DraftClaim(text="A claim.", quotes=[Quote(passage=p, quote=q) for p, q in quotes])
    return Draft(claims=[claim], complete=complete)


def test_quote_is_shown_as_the_document_has_it() -> None:
    answer = check(draft(("P1", "24 days of paid leave. It's agreed")), {"P1": passage()})
    [citation] = answer.claims[0].citations
    assert citation.quote == TEXT[14:48], "line break and curly quote come from the document"
    assert citation.offset == 114
    assert answer.complete


@pytest.mark.parametrize(
    "quote",
    [
        "30 days of paid leave",  # invented
        "4 days of paid leave",  # part of a longer number
        "Staff receive ... paid leave",  # two pieces joined
        "leave",  # too short to prove anything
        "",
        ".* .*",  # must be taken literally
    ],
)
def test_quote_that_is_not_in_the_passage_is_rejected(quote: str) -> None:
    answer = check(draft(("P1", quote)), {"P1": passage()})
    assert answer.claims == []
    assert answer.rejected_quotes == 1
    assert not answer.complete


def test_quote_must_come_from_the_passage_it_names() -> None:
    passages = {"P1": passage("Something else entirely."), "P2": passage()}
    assert check(draft(("P1", "24 days of paid leave")), passages).claims == []
    assert check(draft(("P9", "24 days of paid leave")), passages).claims == []


def test_a_claim_keeps_only_its_real_quotes() -> None:
    answer = check(
        draft(("P1", "made up words"), ("P1", "24 days"), ("P1", "24 days")), {"P1": passage()}
    )
    assert [citation.quote for citation in answer.claims[0].citations] == ["24 days"]
    assert answer.rejected_quotes == 1


def test_dropping_a_claim_makes_the_answer_incomplete() -> None:
    reply = draft(("P1", "24 days"))
    reply.claims.append(DraftClaim(text="Unsupported.", quotes=[]))
    answer = check(reply, {"P1": passage()})
    assert [claim.text for claim in answer.claims] == ["A claim."]
    assert not answer.complete
