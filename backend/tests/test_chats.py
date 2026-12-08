import pytest

from tests.conftest import sign_up

pytestmark = pytest.mark.usefixtures("database")

CONVERSATION = [
    {"role": "user", "content": "Who won the last race?"},
    {"role": "assistant", "content": "Max Verstappen won the Abu Dhabi Grand Prix.", "steps": [], "sources": []},
]


def test_save_list_open_update_and_delete(client):
    sai = sign_up(client)
    created = client.post("/api/chats", headers=sai, json={"messages": CONVERSATION})
    assert created.status_code == 201
    chat_id = created.json()["id"]
    assert created.json()["title"] == "Who won the last race?"

    follow_up = [*CONVERSATION, {"role": "user", "content": "And the one before?"},
                 {"role": "assistant", "content": "…", "streaming": True}]
    assert client.put(f"/api/chats/{chat_id}", headers=sai, json={"messages": follow_up}).status_code == 200

    opened = client.get(f"/api/chats/{chat_id}", headers=sai).json()
    assert len(opened["messages"]) == 4
    assert "streaming" not in opened["messages"][-1]  # never saved as still streaming
    assert opened["messages"][0] == CONVERSATION[0]

    second = client.post("/api/chats", headers=sai, json={"messages": [{"role": "user", "content": "x" * 100}]}).json()
    assert len(second["title"]) == 60 and second["title"].endswith("…")
    listed = client.get("/api/chats", headers=sai).json()
    assert [c["id"] for c in listed] == [second["id"], chat_id]  # newest first
    assert "messages" not in listed[0]

    assert client.delete(f"/api/chats/{chat_id}", headers=sai).status_code == 204
    assert client.get(f"/api/chats/{chat_id}", headers=sai).status_code == 404


def test_other_peoples_chats_are_not_found(client):
    sai = sign_up(client)
    ben = sign_up(client, name="Ben", email="ben@example.com")
    chat_id = client.post("/api/chats", headers=sai, json={"messages": CONVERSATION}).json()["id"]

    assert client.get(f"/api/chats/{chat_id}", headers=ben).status_code == 404
    assert client.put(f"/api/chats/{chat_id}", headers=ben, json={"messages": CONVERSATION}).status_code == 404
    assert client.delete(f"/api/chats/{chat_id}", headers=ben).status_code == 404
    assert client.get("/api/chats", headers=ben).json() == []
    assert client.get(f"/api/chats/{chat_id}", headers=sai).status_code == 200  # still there


def test_guests_cannot_save_chats(client):
    assert client.get("/api/chats").status_code == 401
    assert client.post("/api/chats", json={"messages": CONVERSATION}).status_code == 401


def test_empty_conversation_is_rejected(client):
    sai = sign_up(client)
    assert client.post("/api/chats", headers=sai, json={"messages": []}).status_code == 422
