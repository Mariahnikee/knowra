"""Settings for free hosting: files in the database, the worker in the API, shared limits."""

import io
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.config import Settings
from app.core.storage import DatabaseStorage, FileTooLargeError
from app.ingestion import worker
from app.main import create_app
from tests.fakes import FakeEmbeddings
from tests.integration.conftest import SignUp, account, new_kb, upload_ok

pytestmark = pytest.mark.integration

LEAVE = b"Full-time staff receive 24 days of paid annual leave each year."


def stored_rows(engine: Engine) -> int:
    with engine.connect() as connection:
        return int(connection.execute(text("SELECT count(*) FROM stored_files")).scalar_one())


def test_database_storage_keeps_files_until_deleted(engine: Engine) -> None:
    storage = DatabaseStorage(engine)
    before = stored_rows(engine)
    stored = storage.save(io.BytesIO(b"hello"), max_bytes=10)
    assert stored.size == 5
    assert storage.read(stored.key) == b"hello"
    with storage.local_copy(stored.key) as path:
        assert path is not None
        assert path.read_bytes() == b"hello"
    assert not path.exists(), "the temporary copy is removed"
    storage.delete(stored.key)
    assert storage.read(stored.key) is None
    with storage.local_copy(stored.key) as missing:
        assert missing is None
    with pytest.raises(FileTooLargeError):
        storage.save(io.BytesIO(b"x" * 11), max_bytes=10)
    assert stored_rows(engine) == before
    with pytest.raises(ValueError, match="Invalid storage key"):
        storage.read("../etc/passwd")


def test_upload_processing_download_and_delete_with_files_in_the_database(
    app: FastAPI, engine: Engine, integration_settings: Settings, sign_up: SignUp
) -> None:
    storage = DatabaseStorage(engine)
    app.state.storage = storage
    client = sign_up("Ada")
    kb_id = new_kb(client)
    before = stored_rows(engine)
    document_id = upload_ok(client, kb_id, "leave.txt", LEAVE)
    assert stored_rows(engine) == before + 1
    while worker.process_next(engine, storage, integration_settings, app.state.embedder):
        pass
    assert client.get(f"/api/documents/{document_id}").json()["status"] == "ready"

    download = client.get(f"/api/documents/{document_id}/file")
    assert download.content == LEAVE
    assert download.headers["content-type"] == "application/octet-stream"
    assert download.headers["content-disposition"].startswith('attachment; filename="leave.txt"')

    assert client.delete(f"/api/documents/{document_id}").status_code == 204
    assert stored_rows(engine) == before


def test_worker_runs_inside_the_api(engine: Engine, integration_settings: Settings) -> None:
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, auth_attempts CASCADE"))
    app = create_app(integration_settings.model_copy(update={"run_worker_in_api": True}))
    app.state.embedder = FakeEmbeddings()
    with TestClient(app) as client:
        assert client.post("/api/auth/signup", json=account("Ada")).status_code == 201
        document_id = upload_ok(client, new_kb(client), "leave.txt", LEAVE)
        deadline = time.monotonic() + 30
        status = "queued"
        while status != "ready" and time.monotonic() < deadline:
            time.sleep(0.2)
            status = client.get(f"/api/documents/{document_id}").json()["status"]
        assert status == "ready"
    app.state.engine.dispose()


def test_shared_daily_question_limit(app: FastAPI, sign_up: SignUp) -> None:
    app.state.settings = app.state.settings.model_copy(update={"questions_per_day_all_users": 1})
    ada, bola = sign_up("Ada"), sign_up("Bola")
    question = {"question": "How many days of leave?"}
    assert (
        ada.post(f"/api/knowledge-bases/{new_kb(ada)}/questions", json=question).status_code == 201
    )
    refused = bola.post(f"/api/knowledge-bases/{new_kb(bola)}/questions", json=question)
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "daily_limit_reached"


def test_shared_daily_search_limit(app: FastAPI, sign_up: SignUp) -> None:
    app.state.settings = app.state.settings.model_copy(update={"searches_per_day_all_users": 1})
    ada, bola = sign_up("Ada"), sign_up("Bola")
    query = {"query": "leave"}
    assert ada.post(f"/api/knowledge-bases/{new_kb(ada)}/search", json=query).status_code == 200
    assert bola.post(f"/api/knowledge-bases/{new_kb(bola)}/search", json=query).status_code == 503


def test_shared_daily_signup_limit(app: FastAPI, anonymous: TestClient, sign_up: SignUp) -> None:
    app.state.settings = app.state.settings.model_copy(update={"signups_per_day_all_users": 1})
    sign_up("Ada")
    refused = anonymous.post("/api/auth/signup", json=account("Bola"))
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "signups_closed"


def test_visitor_address_comes_from_the_trusted_proxy_header(
    app: FastAPI, anonymous: TestClient
) -> None:
    header = "x-nf-client-connection-ip"
    app.state.settings = app.state.settings.model_copy(update={"client_ip_header": header})

    def signup(number: int, address: str) -> int:
        body = account(f"Visitor{number}")
        return anonymous.post("/api/auth/signup", json=body, headers={header: address}).status_code

    # Ten new accounts an hour are allowed from one address.
    for number in range(10):
        assert signup(number, "203.0.113.7") == 201
    assert signup(10, "203.0.113.7") == 429
    assert signup(11, "198.51.100.4") == 201, "another visitor behind the same proxy"
