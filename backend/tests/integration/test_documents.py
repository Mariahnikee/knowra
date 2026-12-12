import logging
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.storage import FileStorage
from app.ingestion import worker
from app.ingestion.chunking import chunk_document
from app.ingestion.queue import claim_job, complete_job
from app.ingestion.types import ExtractedDocument, Section
from tests import samples
from tests.integration.conftest import SignUp

pytestmark = pytest.mark.integration

Work = Callable[[], int]


@pytest.fixture
def storage(integration_settings: Settings) -> FileStorage:
    return FileStorage(integration_settings.storage_dir)


@pytest.fixture
def work(
    app: FastAPI, engine: Engine, integration_settings: Settings, storage: FileStorage
) -> Work:
    """Run the real worker until nothing is due. Returns the number of jobs it took."""

    def run() -> int:
        jobs = 0
        while worker.process_next(engine, storage, integration_settings):
            jobs += 1
        return jobs

    return run


def new_kb(client: TestClient, name: str = "Policies") -> str:
    return str(client.post("/api/knowledge-bases", json={"name": name}).json()["id"])


def upload(client: TestClient, kb_id: str, name: str, data: bytes) -> Any:
    return client.post(f"/api/knowledge-bases/{kb_id}/documents", files={"file": (name, data)})


def upload_ok(client: TestClient, kb_id: str, name: str, data: bytes) -> str:
    response = upload(client, kb_id, name, data)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def document(client: TestClient, document_id: str) -> Any:
    return client.get(f"/api/documents/{document_id}").json()


def stored_files(storage: FileStorage) -> set[str]:
    return {path.name for path in storage.root.rglob("*") if path.is_file()}


def make_due(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("UPDATE ingestion_jobs SET available_at = now() - interval '1 s'"))


@pytest.mark.parametrize(
    ("name", "data", "pages", "expected"),
    [
        (
            "a.pdf",
            samples.pdf(["Page one."], ["Returns take 30 days."]),
            2,
            "Returns take 30 days.",
        ),
        ("a.docx", samples.docx(), None, "Standard | $5"),
        ("a.txt", "Café costs €5. <|endoftext|>".encode(), None, "Café costs €5. <|endoftext|>"),
    ],
)
def test_each_file_type_is_processed(
    sign_up: SignUp, work: Work, name: str, data: bytes, pages: int | None, expected: str
) -> None:
    ada = sign_up("Ada")
    kb_id = new_kb(ada)
    document_id = upload_ok(ada, kb_id, name, data)
    assert document(ada, document_id)["status"] == "queued"
    assert work() == 1

    result = document(ada, document_id)
    assert (result["status"], result["failure"], result["page_count"]) == ("ready", None, pages)
    passages = ada.get(f"/api/documents/{document_id}/passages").json()
    assert passages["total"] == result["passage_count"] >= 1
    assert expected in " ".join(item["text"] for item in passages["items"])
    assert ada.get(f"/api/knowledge-bases/{kb_id}/documents").json() == [result]


def test_stored_passages_match_their_place_and_page(
    sign_up: SignUp, work: Work, engine: Engine
) -> None:
    ada = sign_up("Ada")
    pages = [
        [f"Page {p} line {n} describes one company rule." for n in range(40)] for p in range(4)
    ]
    upload_ok(ada, new_kb(ada), "rules.pdf", samples.pdf(*pages))
    work()
    with engine.connect() as connection:
        sections = connection.execute(
            text("SELECT start_offset, page, text FROM document_sections ORDER BY position")
        ).all()
        chunks = connection.execute(text("SELECT * FROM chunks ORDER BY position")).all()
    full = "\n\n".join(section.text for section in sections)
    assert len(chunks) > 2
    for chunk in chunks:
        assert full[chunk.start_offset : chunk.end_offset] == chunk.text
        assert chunk.token_count <= 500
        first = next(s for s in reversed(sections) if s.start_offset <= chunk.start_offset)
        assert chunk.page_start == first.page
    assert max(chunk.page_end for chunk in chunks) == 4


def test_unreadable_file_fails_with_a_reason_and_can_be_retried(
    sign_up: SignUp, work: Work
) -> None:
    ada = sign_up("Ada")
    document_id = upload_ok(ada, new_kb(ada), "locked.pdf", samples.pdf(["x"], password="pw"))
    work()
    failed = document(ada, document_id)
    assert failed["status"] == "failed"
    assert failed["failure"]["code"] == "encrypted"
    assert work() == 0, "a file that cannot work is not retried automatically"

    retried = ada.post(f"/api/documents/{document_id}/retry")
    assert retried.json()["status"] == "queued"
    assert ada.post(f"/api/documents/{document_id}/retry").status_code == 409
    assert work() == 1


def test_duplicate_is_refused_only_within_one_knowledge_base(
    sign_up: SignUp, storage: FileStorage
) -> None:
    ada = sign_up("Ada")
    first, second = new_kb(ada, "First"), new_kb(ada, "Second")
    upload_ok(ada, first, "original.txt", b"Same content.")
    before = stored_files(storage)
    response = upload(ada, first, "copy.txt", b"Same content.")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_document"
    assert "original.txt" in response.json()["error"]["message"]
    assert stored_files(storage) == before, "the rejected copy is not left on disk"
    upload_ok(ada, second, "copy.txt", b"Same content.")


@pytest.mark.parametrize(
    ("name", "data", "status", "code"),
    [
        ("virus.exe", b"MZ", 415, "unsupported_type"),
        ("fake.pdf", b"MZ", 422, "type_mismatch"),
        ("empty.txt", b"", 422, "empty_file"),
        ("big.txt", b"x" * (64 * 1024 + 1), 413, "file_too_large"),
        ("huge.txt", b"x" * (90 * 1024), 413, "request_too_large"),
    ],
)
def test_bad_uploads_are_refused(
    sign_up: SignUp, storage: FileStorage, name: str, data: bytes, status: int, code: str
) -> None:
    ada = sign_up("Ada")
    before = stored_files(storage)
    response = upload(ada, new_kb(ada), name, data)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert stored_files(storage) == before


def test_upload_without_a_file_is_refused(sign_up: SignUp) -> None:
    ada = sign_up("Ada")
    response = ada.post(f"/api/knowledge-bases/{new_kb(ada)}/documents")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "file_required"


def test_number_of_documents_is_limited(app: FastAPI, sign_up: SignUp) -> None:
    app.state.settings = app.state.settings.model_copy(update={"max_documents_per_user": 1})
    ada = sign_up("Ada")
    kb_id = new_kb(ada)
    upload_ok(ada, kb_id, "a.txt", b"one")
    assert upload(ada, kb_id, "b.txt", b"two").json()["error"]["code"] == "limit_reached"


def test_another_user_cannot_reach_a_document(
    sign_up: SignUp, work: Work, anonymous: TestClient
) -> None:
    ada, bola = sign_up("Ada"), sign_up("Bola")
    kb_id = new_kb(ada)
    document_id = upload_ok(ada, kb_id, "salaries.txt", b"Confidential salary data.")
    work()
    before = document(ada, document_id)

    def attempts(client: TestClient) -> list[Any]:
        return [
            client.get(f"/api/knowledge-bases/{kb_id}/documents"),
            upload(client, kb_id, "planted.txt", b"planted"),
            client.get(f"/api/documents/{document_id}"),
            client.get(f"/api/documents/{document_id}/passages"),
            client.get(f"/api/documents/{document_id}/file"),
            client.post(f"/api/documents/{document_id}/retry"),
            client.delete(f"/api/documents/{document_id}"),
        ]

    for response in attempts(bola):
        assert response.status_code == 404
        assert "salar" not in response.text.lower()
    assert [response.status_code for response in attempts(anonymous)] == [401] * 7
    assert document(ada, document_id) == before
    assert len(ada.get(f"/api/knowledge-bases/{kb_id}/documents").json()) == 1


def test_database_refuses_a_document_with_the_wrong_owner(sign_up: SignUp, engine: Engine) -> None:
    ada, bola = sign_up("Ada"), sign_up("Bola")
    document_id = upload_ok(ada, new_kb(ada), "a.txt", b"text")
    bola_id = bola.get("/api/auth/me").json()["id"]
    with engine.connect() as connection, pytest.raises(Exception, match="foreign key"):
        connection.execute(
            text("UPDATE documents SET owner_id = :owner WHERE id = :id"),
            {"owner": bola_id, "id": document_id},
        )


def test_download_returns_the_original_as_an_attachment(sign_up: SignUp) -> None:
    ada = sign_up("Ada")
    data = b"<script>alert(1)</script>"
    document_id = upload_ok(ada, new_kb(ada), "page.txt", data)
    response = ada.get(f"/api/documents/{document_id}/file")
    assert response.content == data
    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["content-disposition"].startswith("attachment")
    assert response.headers["x-content-type-options"] == "nosniff"


def test_deleting_removes_the_file_and_its_passages(
    sign_up: SignUp, work: Work, engine: Engine, storage: FileStorage
) -> None:
    ada = sign_up("Ada")
    before = stored_files(storage)
    kb_id, other = new_kb(ada), new_kb(ada, "Other")
    document_id = upload_ok(ada, kb_id, "a.txt", b"First document.")
    upload_ok(ada, kb_id, "b.txt", b"Second document.")
    upload_ok(ada, other, "c.txt", b"Kept document.")
    work()
    assert ada.delete(f"/api/documents/{document_id}").status_code == 204
    assert ada.get(f"/api/documents/{document_id}").status_code == 404
    assert len(stored_files(storage) - before) == 2
    assert ada.delete(f"/api/knowledge-bases/{kb_id}").status_code == 204
    assert len(stored_files(storage) - before) == 1
    with engine.connect() as connection:
        remaining = connection.scalars(text("SELECT text FROM chunks")).all()
    assert remaining == ["Kept document."]


def test_unexpected_error_is_retried_then_reported(
    sign_up: SignUp,
    work: Work,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    ada = sign_up("Ada")
    document_id = upload_ok(ada, new_kb(ada), "a.txt", b"Good text.")

    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("temporary fault")

    with monkeypatch.context() as patch, caplog.at_level(logging.CRITICAL):
        patch.setattr(worker, "extract", broken)
        assert work() == 1
        assert document(ada, document_id)["status"] == "queued"
        assert work() == 0, "it waits before trying again"
        make_due(engine)
        assert work() == 1
    make_due(engine)
    assert work() == 1
    assert document(ada, document_id)["status"] == "ready", "the third attempt succeeds"


def test_job_of_a_dead_worker_is_taken_over_then_abandoned(sign_up: SignUp, engine: Engine) -> None:
    ada = sign_up("Ada")
    document_id = upload_ok(ada, new_kb(ada), "a.txt", b"Text.")
    with Session(engine) as session:
        for attempt in (1, 2, 3):
            job = claim_job(session)
            assert job is not None and job.attempt == attempt
            assert claim_job(session) is None, "a leased job cannot be taken twice"
            make_due(engine)
        assert claim_job(session) is None
    result = document(ada, document_id)
    assert (result["status"], result["failure"]["code"]) == ("failed", "internal")


def test_late_results_are_discarded(sign_up: SignUp, engine: Engine) -> None:
    ada = sign_up("Ada")
    document_id = upload_ok(ada, new_kb(ada), "a.txt", b"Text.")

    def finish(session: Session, job: Any, content: str) -> bool:
        extracted = ExtractedDocument([Section(content)])
        chunks = chunk_document(extracted, size=50, overlap=0, count=len)
        return complete_job(session, job, extracted, chunks)

    with Session(engine) as session:
        slow = claim_job(session)
        make_due(engine)
        fast = claim_job(session)
        assert finish(session, fast, "new result")
        assert not finish(session, slow, "old result")
        passages = ada.get(f"/api/documents/{document_id}/passages").json()["items"]
        assert [item["text"] for item in passages] == ["new result"]

        doomed = upload_ok(ada, new_kb(ada, "Other"), "b.txt", b"Text.")
        job = claim_job(session)
        assert ada.delete(f"/api/documents/{doomed}").status_code == 204
        assert not finish(session, job, "for a deleted document")


def test_document_text_never_reaches_the_log(
    sign_up: SignUp, work: Work, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    ada = sign_up("Ada")
    document_id = upload_ok(ada, new_kb(ada), "a.txt", b"Top secret merger.")

    def too_long_for_its_column(*args: Any, **kwargs: Any) -> Any:
        section = Section("Top secret merger.", heading="Top secret" * 100)
        return ExtractedDocument([section])

    monkeypatch.setattr(worker, "extract", too_long_for_its_column)
    with caplog.at_level(logging.DEBUG):
        work()
    assert document(ada, document_id)["status"] == "queued"
    assert "Unexpected failure" in caplog.text
    assert "secret" not in caplog.text


def test_unknown_document_is_not_found(sign_up: SignUp) -> None:
    assert sign_up("Ada").get(f"/api/documents/{uuid.uuid4()}").status_code == 404
