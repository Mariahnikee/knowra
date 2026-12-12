from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.config import Settings
from app.main import create_app


class Credentials(BaseModel):
    password: int


@pytest.fixture
def client(unit_settings: Settings) -> Iterator[TestClient]:
    app = create_app(unit_settings)

    @app.post("/test/echo")
    def echo(body: Credentials) -> Credentials:
        return body

    @app.get("/test/crash")
    def crash() -> None:
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def test_live_does_not_need_the_database(client: TestClient) -> None:
    response = client.get("/api/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_ready_reports_503_without_leaking_connection_details(client: TestClient) -> None:
    response = client.get("/api/health/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert "hunter2" not in response.text
    assert "127.0.0.1" not in response.text


def test_unknown_route_uses_the_error_format(client: TestClient) -> None:
    response = client.get("/api/nothing-here")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_client_cannot_choose_the_request_id(client: TestClient) -> None:
    response = client.get("/api/health/live", headers={"X-Request-ID": "forged"})
    assert response.headers["X-Request-ID"] != "forged"


def test_validation_error_names_the_field_but_not_the_value(client: TestClient) -> None:
    response = client.post("/test/echo", json={"password": "my-real-password"})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "body.password"
    assert "my-real-password" not in response.text


def test_unexpected_error_hides_internals(client: TestClient) -> None:
    response = client.get("/test/crash")
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert "secret internal detail" not in response.text


def test_declared_oversized_body_is_rejected(client: TestClient) -> None:
    response = client.post("/test/echo", content=b"x" * 1025)
    assert response.status_code == 413
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


def test_streamed_oversized_body_is_rejected(client: TestClient) -> None:
    def chunks() -> Iterator[bytes]:
        for _ in range(5):
            yield b"x" * 512

    # Sent chunked, so there is no Content-Length to check up front.
    response = client.post(
        "/test/echo", content=chunks(), headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413
    assert response.json()["error"]["message"] == "The request is too large."


def test_body_within_the_limit_is_accepted(client: TestClient) -> None:
    response = client.post("/test/echo", json={"password": 1})
    assert response.status_code == 200
