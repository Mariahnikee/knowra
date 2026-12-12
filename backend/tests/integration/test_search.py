import logging
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.embeddings.provider import EmbeddingError
from app.ingestion.reindex import queue_outdated
from tests import samples
from tests.fakes import FakeEmbeddings
from tests.integration.conftest import SignUp, Work, new_kb, upload_ok

pytestmark = pytest.mark.integration

LEAVE = b"Full-time staff receive 24 days of paid annual leave each year."
RETURNS = b"Customers may return unopened items within 30 days of delivery."
SECURITY = b"Report a lost laptop to the security team within one hour."


def search(client: TestClient, kb_id: str, query: str, **options: Any) -> Any:
    body = {"query": query} | options
    return client.post(f"/api/knowledge-bases/{kb_id}/search", json=body)


def found(client: TestClient, kb_id: str, query: str, **options: Any) -> list[str]:
    response = search(client, kb_id, query, **options)
    assert response.status_code == 200, response.text
    return [result["filename"] for result in response.json()["results"]]


@pytest.fixture
def ada(sign_up: SignUp) -> TestClient:
    return sign_up("Ada")


@pytest.fixture
def library(ada: TestClient, work: Work) -> tuple[str, dict[str, str]]:
    """Ada's knowledge base and the IDs of its three documents."""
    kb_id = new_kb(ada)
    ids = {
        "leave.txt": upload_ok(ada, kb_id, "leave.txt", LEAVE),
        "returns.pdf": upload_ok(
            ada, kb_id, "returns.pdf", samples.pdf(["Cover page."], [RETURNS.decode()])
        ),
        "security.txt": upload_ok(ada, kb_id, "security.txt", SECURITY),
    }
    assert work() == 3
    return kb_id, ids


def test_best_match_comes_first(ada: TestClient, library: tuple[str, dict[str, str]]) -> None:
    kb_id, ids = library
    response = search(ada, kb_id, "how many days of annual leave do staff receive")
    results = response.json()["results"]
    assert results[0]["document_id"] == ids["leave.txt"]
    assert results[0]["text"] == LEAVE.decode()
    scores = [result["similarity"] for result in results]
    assert scores == sorted(scores, reverse=True)
    assert all(0.2 <= score <= 1 for score in scores)


def test_pdf_result_gives_its_pages(ada: TestClient, library: tuple[str, dict[str, str]]) -> None:
    result = search(ada, library[0], "return unopened items").json()["results"][0]
    assert result["filename"] == "returns.pdf"
    assert (result["page_start"], result["page_end"]) == (1, 2)


def test_unrelated_question_finds_nothing(
    ada: TestClient, library: tuple[str, dict[str, str]]
) -> None:
    assert found(ada, library[0], "quantum chromodynamics") == []


def test_limit_and_metadata_filters(ada: TestClient, library: tuple[str, dict[str, str]]) -> None:
    kb_id, ids = library
    query = "days within staff items laptop"
    assert len(found(ada, kb_id, query)) == 3
    assert len(found(ada, kb_id, query, limit=1)) == 1
    assert found(ada, kb_id, query, file_types=["pdf"]) == ["returns.pdf"]
    assert found(ada, kb_id, query, document_ids=[ids["security.txt"]]) == ["security.txt"]
    both = {"document_ids": [ids["security.txt"]], "file_types": ["pdf"]}
    assert found(ada, kb_id, query, **both) == []


def test_search_never_crosses_users_or_knowledge_bases(
    ada: TestClient,
    library: tuple[str, dict[str, str]],
    sign_up: SignUp,
    work: Work,
    anonymous: TestClient,
) -> None:
    kb_id, ids = library
    bola = sign_up("Bola")
    bola_kb = new_kb(bola)
    upload_ok(bola, bola_kb, "bola.txt", LEAVE)
    other_kb = new_kb(ada, "Other")
    upload_ok(ada, other_kb, "other.txt", LEAVE)
    work()
    query = LEAVE.decode()

    assert found(bola, bola_kb, query) == ["bola.txt"]
    assert "bola.txt" not in found(ada, kb_id, query)
    assert "other.txt" not in found(ada, kb_id, query)
    # Asking for someone else's document by its ID must not reach it either.
    assert found(bola, bola_kb, query, document_ids=[ids["leave.txt"]]) == []
    refused = search(bola, kb_id, query)
    assert refused.status_code == 404
    assert "leave" not in refused.text
    assert search(anonymous, kb_id, query).status_code == 401


def test_deleted_document_is_no_longer_found(
    ada: TestClient, library: tuple[str, dict[str, str]]
) -> None:
    kb_id, ids = library
    ada.delete(f"/api/documents/{ids['leave.txt']}")
    assert "leave.txt" not in found(ada, kb_id, LEAVE.decode())


@pytest.mark.parametrize(
    "body",
    [
        {"query": ""},
        {"query": " \n\x00 "},
        {"query": "x" * 1001},
        {"query": "x", "limit": 21},
        {"query": "x", "document_ids": []},
        {"query": "x", "file_types": ["exe"]},
    ],
)
def test_invalid_search_is_rejected_before_it_costs_anything(
    ada: TestClient, embedder: FakeEmbeddings, body: dict[str, Any]
) -> None:
    kb_id = new_kb(ada)
    assert ada.post(f"/api/knowledge-bases/{kb_id}/search", json=body).status_code == 422
    assert embedder.received == []


def test_searches_are_limited_for_each_user(
    app: FastAPI, ada: TestClient, sign_up: SignUp, engine: Engine, embedder: FakeEmbeddings
) -> None:
    app.state.settings = app.state.settings.model_copy(
        update={"searches_per_minute": 2, "searches_per_day": 3}
    )
    kb_id = new_kb(ada)
    statuses = [search(ada, kb_id, "leave").status_code for _ in range(3)]
    assert statuses == [200, 200, 429]
    assert len(embedder.received) == 2
    bola = sign_up("Bola")
    assert search(bola, new_kb(bola), "leave").status_code == 200

    with engine.begin() as connection:
        connection.execute(
            text("UPDATE usage_events SET created_at = created_at - interval '2 minutes'")
        )
    assert search(ada, kb_id, "leave").status_code == 200
    daily = search(ada, kb_id, "leave")
    assert daily.status_code == 429
    assert "tomorrow" in daily.json()["error"]["message"]


def test_search_reports_an_outage_without_details(
    ada: TestClient, embedder: FakeEmbeddings, caplog: pytest.LogCaptureFixture
) -> None:
    kb_id = new_kb(ada)
    embedder.error = EmbeddingError("OpenAI returned 500", temporary=True)
    with caplog.at_level(logging.DEBUG):
        response = search(ada, kb_id, "a private question")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "search_unavailable"
    assert "OpenAI" not in response.text
    assert "a private question" not in caplog.text


@pytest.mark.parametrize(("temporary", "status"), [(True, "queued"), (False, "failed")])
def test_indexing_failure_is_retried_only_if_temporary(
    ada: TestClient, work: Work, embedder: FakeEmbeddings, temporary: bool, status: str
) -> None:
    kb_id = new_kb(ada)
    document_id = upload_ok(ada, kb_id, "leave.txt", LEAVE)
    embedder.error = EmbeddingError("unavailable", temporary=temporary)
    assert work() == 1
    result = ada.get(f"/api/documents/{document_id}").json()
    assert result["status"] == status
    assert (result["failure"] or {}).get("code") == (None if temporary else "indexing")

    if not temporary:
        embedder.error = None
        ada.post(f"/api/documents/{document_id}/retry")
        assert work() == 1
        assert found(ada, kb_id, "annual leave") == ["leave.txt"]


def test_file_name_helps_search(ada: TestClient, work: Work) -> None:
    kb_id = new_kb(ada)
    upload_ok(ada, kb_id, "Parental policy.txt", b"Sixteen weeks at full pay.")
    work()
    result = search(ada, kb_id, "parental policy").json()["results"][0]
    assert result["text"] == "Sixteen weeks at full pay.", "the stored passage is unchanged"


def test_changing_the_model_needs_a_reindex(
    ada: TestClient,
    library: tuple[str, dict[str, str]],
    engine: Engine,
    embedder: FakeEmbeddings,
    work: Work,
) -> None:
    kb_id, _ = library
    embedder.model = "fake-2"
    assert found(ada, kb_id, LEAVE.decode()) == [], "vectors of two models are never compared"
    with Session(engine) as session:
        assert queue_outdated(session, "fake-2") == 3
        assert queue_outdated(session, "fake-2") == 0
    assert work() == 3
    assert found(ada, kb_id, LEAVE.decode())[0] == "leave.txt"
