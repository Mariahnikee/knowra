import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.integration.conftest import SignUp

pytestmark = pytest.mark.integration

URL = "/api/knowledge-bases"


def create(client: TestClient, name: str, description: str = "") -> str:
    response = client.post(URL, json={"name": name, "description": description})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def names(client: TestClient) -> list[str]:
    return [item["name"] for item in client.get(URL).json()]


def test_create_edit_and_delete(sign_up: SignUp) -> None:
    ada = sign_up("Ada")
    create(ada, "policies")
    kb_id = create(ada, "  Contracts ", "Supplier agreements")
    assert names(ada) == ["Contracts", "policies"]

    renamed = ada.patch(f"{URL}/{kb_id}", json={"name": "Agreements"})
    assert renamed.status_code == 200
    assert renamed.json()["description"] == "Supplier agreements"
    assert ada.get(f"{URL}/{kb_id}").json() == renamed.json()

    assert ada.delete(f"{URL}/{kb_id}").status_code == 204
    assert names(ada) == ["policies"]


def test_another_user_cannot_see_or_change_it(sign_up: SignUp) -> None:
    ada, bola = sign_up("Ada"), sign_up("Bola")
    kb_id = create(ada, "Private contracts", "Confidential")
    before = ada.get(f"{URL}/{kb_id}").json()

    assert names(bola) == []
    attempts = [
        bola.get(f"{URL}/{kb_id}"),
        bola.patch(f"{URL}/{kb_id}", json={"name": "Taken over"}),
        bola.delete(f"{URL}/{kb_id}"),
    ]
    missing = bola.get(f"{URL}/{uuid.uuid4()}").json()["error"]
    for response in attempts:
        assert response.status_code == 404
        error = response.json()["error"]
        assert (error["code"], error["message"]) == (missing["code"], missing["message"])
        assert "Private" not in response.text

    assert ada.get(f"{URL}/{kb_id}").json() == before


def test_owner_cannot_be_chosen_by_the_client(sign_up: SignUp) -> None:
    ada, bola = sign_up("Ada"), sign_up("Bola")
    ada_id = ada.get("/api/auth/me").json()["id"]
    bola.post(URL, json={"name": "Planted", "owner_id": ada_id})
    assert names(ada) == []
    assert names(bola) == ["Planted"]


def test_every_route_needs_a_login(app: FastAPI, anonymous: TestClient) -> None:
    item = f"{URL}/{uuid.uuid4()}"
    responses = [
        anonymous.get(URL),
        anonymous.post(URL, json={"name": "x"}),
        anonymous.get(item),
        anonymous.patch(item, json={"name": "x"}),
        anonymous.delete(item),
    ]
    assert [response.status_code for response in responses] == [401] * 5


def test_names_are_unique_for_each_owner(sign_up: SignUp) -> None:
    ada, bola = sign_up("Ada"), sign_up("Bola")
    create(ada, "Contracts")
    other = create(ada, "Policies")
    create(bola, "Contracts")
    for response in (
        ada.post(URL, json={"name": "CONTRACTS"}),
        ada.patch(f"{URL}/{other}", json={"name": "contracts"}),
    ):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "name_taken"


@pytest.mark.parametrize("body", [{}, {"name": None}, {"name": " "}, {"name": "x" * 101}])
def test_invalid_changes_are_rejected(sign_up: SignUp, body: dict[str, str | None]) -> None:
    ada = sign_up("Ada")
    kb_id = create(ada, "Contracts")
    assert ada.patch(f"{URL}/{kb_id}", json=body).status_code == 422


def test_number_per_user_is_limited(app: FastAPI, sign_up: SignUp) -> None:
    app.state.settings = app.state.settings.model_copy(update={"max_knowledge_bases_per_user": 1})
    ada = sign_up("Ada")
    create(ada, "Contracts")
    response = ada.post(URL, json={"name": "Policies"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "limit_reached"


def test_deleting_a_user_deletes_their_data(engine: Engine, sign_up: SignUp) -> None:
    create(sign_up("Ada"), "Contracts")
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM users"))
        assert connection.scalar(text("SELECT count(*) FROM knowledge_bases")) == 0
        assert connection.scalar(text("SELECT count(*) FROM user_sessions")) == 0
