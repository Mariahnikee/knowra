from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.auth.sessions import COOKIE_NAME
from tests.integration.conftest import PASSWORD, SignUp, account

pytestmark = pytest.mark.integration


def login(client: TestClient, email: str, password: str = PASSWORD) -> int:
    body = {"email": email, "password": password}
    return client.post("/api/auth/login", json=body).status_code


def test_sign_up_logs_the_user_in(anonymous: TestClient) -> None:
    response = anonymous.post(
        "/api/auth/signup", json=account("Ada") | {"email": "Ada@Example.com"}
    )
    assert response.status_code == 201
    assert response.json()["email"] == "ada@example.com"
    assert "password" not in response.text
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert anonymous.get("/api/auth/me").json()["name"] == "Ada"


def test_secrets_are_stored_only_as_hashes(engine: Engine, sign_up: SignUp) -> None:
    token = sign_up("Ada").cookies[COOKIE_NAME]
    with engine.connect() as connection:
        stored_password = connection.scalar(text("SELECT password_hash FROM users"))
        stored_token = connection.scalar(text("SELECT token_hash FROM user_sessions"))
    assert stored_password is not None and stored_password.startswith("$argon2id$")
    assert stored_token is not None and token.encode() not in bytes(stored_token)


def test_duplicate_email_is_rejected_whatever_its_case(
    anonymous: TestClient, sign_up: SignUp
) -> None:
    sign_up("Ada")
    response = anonymous.post(
        "/api/auth/signup", json=account("Ada") | {"email": "ADA@example.com"}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"password": "too short"}, "body.password"),
        ({"email": "not-an-email"}, "body.email"),
        ({"name": "   "}, "body.name"),
        ({"name": "bad\x00name"}, "body.name"),
    ],
)
def test_invalid_sign_up_is_rejected(
    anonymous: TestClient, change: dict[str, str], field: str
) -> None:
    response = anonymous.post("/api/auth/signup", json=account("Ada") | change)
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


def test_wrong_password_and_unknown_email_look_the_same(
    anonymous: TestClient, sign_up: SignUp
) -> None:
    sign_up("Ada")
    errors = []
    for email in ("ada@example.com", "nobody@example.com"):
        body = {"email": email, "password": "wrong password"}
        response = anonymous.post("/api/auth/login", json=body)
        assert response.status_code == 401
        error = response.json()["error"]
        errors.append((error["code"], error["message"]))
    assert errors[0] == errors[1]


def test_log_out_ends_the_session_on_the_server(app: FastAPI, sign_up: SignUp) -> None:
    client = sign_up("Ada")
    stolen = TestClient(app, cookies={COOKIE_NAME: client.cookies[COOKIE_NAME]})
    assert stolen.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert COOKIE_NAME not in client.cookies
    assert stolen.get("/api/auth/me").status_code == 401


def test_logging_in_again_replaces_the_old_session(app: FastAPI, sign_up: SignUp) -> None:
    client = sign_up("Ada")
    old = client.cookies[COOKIE_NAME]
    assert login(client, "ada@example.com") == 200
    assert client.cookies[COOKIE_NAME] != old
    assert TestClient(app, cookies={COOKIE_NAME: old}).get("/api/auth/me").status_code == 401


def test_expired_session_is_rejected(engine: Engine, sign_up: SignUp) -> None:
    client = sign_up("Ada")
    with engine.begin() as connection:
        connection.execute(text("UPDATE user_sessions SET expires_at = now() - interval '1 s'"))
    assert client.get("/api/auth/me").status_code == 401


def test_repeated_failures_are_blocked_even_with_the_right_password(
    anonymous: TestClient, engine: Engine, sign_up: SignUp
) -> None:
    sign_up("Ada")
    sign_up("Bola")
    for _ in range(5):
        assert login(anonymous, "ada@example.com", "wrong password") == 401
    blocked = anonymous.post(
        "/api/auth/login", json={"email": "ada@example.com", "password": PASSWORD}
    )
    assert blocked.status_code == 429
    assert 0 < int(blocked.headers["Retry-After"]) <= 901
    assert login(anonymous, "bola@example.com") == 200, "another account is unaffected"

    with engine.begin() as connection:
        connection.execute(
            text("UPDATE auth_attempts SET created_at = created_at - interval '16 minutes'")
        )
    assert login(anonymous, "ada@example.com") == 200


def test_parallel_guesses_cannot_exceed_the_limit(app: FastAPI, sign_up: SignUp) -> None:
    sign_up("Ada")
    with ThreadPoolExecutor(12) as pool:
        statuses = list(
            pool.map(
                lambda _: login(TestClient(app), "ada@example.com", "wrong password"), range(12)
            )
        )
    assert statuses.count(401) == 5
    assert statuses.count(429) == 7


def test_success_resets_the_failure_count(anonymous: TestClient, sign_up: SignUp) -> None:
    sign_up("Ada")
    for _ in range(2):
        for _ in range(4):
            assert login(anonymous, "ada@example.com", "wrong password") == 401
        assert login(anonymous, "ada@example.com") == 200


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"Sec-Fetch-Site": "cross-site"}, 403),
        ({"Sec-Fetch-Site": "same-site"}, 403),
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "null"}, 403),
        ({"Origin": "http://testserver"}, 204),
        ({"Sec-Fetch-Site": "same-origin"}, 204),
    ],
)
def test_cross_site_requests_are_refused(
    sign_up: SignUp, headers: dict[str, str], expected: int
) -> None:
    client = sign_up("Ada")
    assert client.post("/api/auth/logout", headers=headers).status_code == expected
