from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.integration.conftest import SignUp, Work, new_kb, upload_ok

pytestmark = pytest.mark.integration


def ask(client: TestClient, kb_id: str, question: str, **extra: Any) -> str:
    body = {"question": question} | extra
    response = client.post(f"/api/knowledge-bases/{kb_id}/questions", json=body)
    assert response.status_code == 201, response.text
    return str(response.json()["conversation_id"])


def titles(client: TestClient, **params: Any) -> list[str]:
    response = client.get("/api/conversations", params=params)
    assert response.status_code == 200, response.text
    return [item["title"] for item in response.json()]


def test_overview_counts_only_the_users_own_items(sign_up: SignUp, work: Work) -> None:
    ada, grace = sign_up("Ada"), sign_up("Grace")
    other = new_kb(grace)
    upload_ok(grace, other, "secret.txt", b"Grace only.")
    kb_id = new_kb(ada)
    upload_ok(ada, kb_id, "good.txt", b"Staff receive 24 days of leave.")
    upload_ok(ada, kb_id, "bad.pdf", b"%PDF-1.7 damaged")
    work()
    upload_ok(ada, kb_id, "waiting.txt", b"Not processed yet.")
    conversation = ask(ada, kb_id, "How much leave?")
    ask(ada, kb_id, "And part-time?", conversation_id=conversation)
    gone = ask(ada, kb_id, "Something else?")
    ada.delete(f"/api/conversations/{gone}")

    overview = ada.get("/api/overview").json()
    assert overview["knowledge_bases"] == 1
    assert overview["documents"] == {
        "total": 3,
        "queued": 1,
        "processing": 0,
        "ready": 1,
        "failed": 1,
    }
    assert overview["questions"] == 2
    assert overview["questions_last_day"] == 3
    assert overview["limits"]["questions_per_day"] == 100
    names = [item["filename"] for item in overview["recent_documents"]]
    assert names == ["waiting.txt", "bad.pdf", "good.txt"]
    assert [item["title"] for item in overview["recent_conversations"]] == ["How much leave?"]


def test_overview_of_a_new_account_is_empty(sign_up: SignUp) -> None:
    overview = sign_up("Ada").get("/api/overview").json()
    assert overview["documents"]["total"] == overview["questions"] == 0
    assert overview["recent_documents"] == overview["recent_conversations"] == []


def test_library_lists_documents_from_every_knowledge_base(sign_up: SignUp) -> None:
    ada, grace = sign_up("Ada"), sign_up("Grace")
    first, second = new_kb(ada, "First"), new_kb(ada, "Second")
    upload_ok(ada, first, "one.txt", b"One.")
    upload_ok(ada, second, "two.txt", b"Two.")
    upload_ok(grace, new_kb(grace), "secret.txt", b"Grace only.")
    found = [(d["filename"], d["knowledge_base_id"]) for d in ada.get("/api/documents").json()]
    assert found == [("two.txt", second), ("one.txt", first)]


def test_history_can_be_searched_and_paged(sign_up: SignUp) -> None:
    ada, grace = sign_up("Ada"), sign_up("Grace")
    kb_id = new_kb(ada)
    leave = ask(ada, kb_id, "How much leave?")
    ask(ada, kb_id, "Is 100% pay given?")
    ask(ada, kb_id, "What about laptops?")
    ask(ada, kb_id, "And on weekends?", conversation_id=leave)
    ask(grace, new_kb(grace), "Grace and weekends?")

    assert titles(ada) == ["How much leave?", "What about laptops?", "Is 100% pay given?"]
    assert titles(ada, limit=2) == ["How much leave?", "What about laptops?"]
    assert titles(ada, limit=2, offset=2) == ["Is 100% pay given?"]
    # A follow-up question finds the conversation it is in.
    assert titles(ada, containing=" WEEKENDS ") == ["How much leave?"]
    # Wildcards are ordinary characters.
    assert titles(ada, containing="%") == ["Is 100% pay given?"]
    assert titles(ada, containing="_") == []
    assert ada.get("/api/conversations", params={"limit": 1000}).status_code == 422
    assert ada.get("/api/conversations", params={"containing": "\x00"}).status_code == 422
