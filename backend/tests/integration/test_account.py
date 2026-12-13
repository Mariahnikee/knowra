import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.storage import FileStorage
from tests.fakes import FakeAnswers
from tests.integration.conftest import PASSWORD, SignUp, Work, account, new_kb, upload_ok

pytestmark = pytest.mark.integration

NEW_PASSWORD = "seven quiet lanterns"


def log_in(app: FastAPI, name: str, password: str = PASSWORD) -> TestClient:
    client = TestClient(app)
    body = {"email": account(name)["email"], "password": password}
    client.post("/api/auth/login", json=body)
    return client


def is_logged_in(client: TestClient) -> bool:
    return client.get("/api/auth/me").status_code == 200


def change_password(client: TestClient, current: str, new: str = NEW_PASSWORD) -> int:
    body = {"current_password": current, "new_password": new}
    return client.post("/api/account/password", json=body).status_code


def test_name_can_be_changed(sign_up: SignUp) -> None:
    ada = sign_up("Ada")
    grace = sign_up("Grace")
    assert ada.patch("/api/account", json={"name": " Ada Lovelace "}).json()["name"] == (
        "Ada Lovelace"
    )
    assert ada.get("/api/auth/me").json()["name"] == "Ada Lovelace"
    assert grace.get("/api/auth/me").json()["name"] == "Grace"
    assert ada.patch("/api/account", json={"name": "  "}).status_code == 422


def test_new_password_replaces_the_old_one_and_ends_other_sessions(
    app: FastAPI, sign_up: SignUp
) -> None:
    here, grace = sign_up("Ada"), sign_up("Grace")
    elsewhere = log_in(app, "Ada")
    assert is_logged_in(elsewhere)
    assert change_password(here, PASSWORD) == 204
    assert is_logged_in(here)
    assert not is_logged_in(elsewhere)
    assert is_logged_in(grace)
    assert not is_logged_in(log_in(app, "Ada"))
    assert is_logged_in(log_in(app, "Ada", NEW_PASSWORD))


def test_changes_need_the_current_password(app: FastAPI, sign_up: SignUp) -> None:
    ada = sign_up("Ada")
    assert change_password(ada, "a wrong password") == 403
    assert change_password(ada, PASSWORD, "short") == 422
    response = ada.post("/api/account/delete", json={"password": "a wrong password"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "wrong_password"
    assert is_logged_in(log_in(app, "Ada"))


def test_guessing_the_current_password_is_limited(sign_up: SignUp) -> None:
    ada = sign_up("Ada")
    assert [change_password(ada, "a wrong password") for _ in range(6)] == [403] * 5 + [429]


def test_deleting_an_account_removes_everything_it_owned(
    app: FastAPI,
    engine: Engine,
    sign_up: SignUp,
    work: Work,
    answers: FakeAnswers,
    storage: FileStorage,
) -> None:
    ada, grace = sign_up("Ada"), sign_up("Grace")
    files = {}
    for name, client in (("Ada", ada), ("Grace", grace)):
        kb_id = new_kb(client)
        upload_ok(client, kb_id, "leave.txt", f"{name} has 24 days of paid leave.".encode())
        work()
        question = {"question": "How many days of paid leave?"}
        path = f"/api/knowledge-bases/{kb_id}/questions"
        assert client.post(path, json=question).status_code == 201
    with engine.connect() as connection:
        query = text(
            "SELECT u.name, d.storage_key FROM documents d JOIN users u ON u.id = owner_id"
        )
        for name, key in connection.execute(query):
            files[name] = storage.path(key)
    assert all(path.is_file() for path in files.values())

    assert ada.post("/api/account/delete", json={"password": PASSWORD}).status_code == 204

    assert not is_logged_in(ada)
    assert not is_logged_in(log_in(app, "Ada"))
    assert not files["Ada"].exists()
    assert files["Grace"].is_file()
    tables = ("users", "user_sessions", "knowledge_bases", "documents", "chunks", "conversations")
    with engine.connect() as connection:
        for table in (*tables, "turns", "usage_events"):
            count = connection.scalar(text(f"SELECT count(*) FROM {table}"))  # noqa: S608
            assert count == 1, table
    assert len(grace.get("/api/conversations").json()) == 1


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("PATCH", "/api/account"),
        ("POST", "/api/account/password"),
        ("POST", "/api/account/delete"),
        ("GET", "/api/overview"),
        ("GET", "/api/documents"),
    ],
)
def test_login_is_required(anonymous: TestClient, method: str, path: str) -> None:
    body: dict[str, str] | None = None if method == "GET" else {}
    assert anonymous.request(method, path, json=body).status_code == 401
