"""Ask AI's stream, its time limit and the per-visitor / daily question limits.
Gemini is never called: the assistant and the client are replaced."""

import json

import pytest

from app import assistant, config, llm, rag
from app.routers import chat
from tests.conftest import sign_up

QUESTION = {"message": "Who won the last race?", "history": []}


def events(response) -> list[tuple[str, object]]:
    """The (event, data) pairs of a Server-Sent Events response."""
    out = []
    for block in response.text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


@pytest.fixture(autouse=True)
def fresh_limits(monkeypatch):
    monkeypatch.setattr(chat, "_asked", {})
    monkeypatch.setattr(chat, "_today", {"day": None, "count": 0})
    monkeypatch.setattr(llm, "chat_client", lambda: object())  # no API key needed


@pytest.fixture
def answer(monkeypatch):
    """Replace the assistant with one that answers "Max Verstappen." in two tokens."""

    def run(message, history):
        yield "token", "Max "
        yield "token", "Verstappen."

    monkeypatch.setattr(assistant, "run", run)


def test_answer_streams_tokens_then_done(client, answer):
    r = client.post("/api/chat", json=QUESTION)
    assert r.status_code == 200
    assert events(r) == [("token", "Max "), ("token", "Verstappen."), ("done", {})]


def test_slow_answer_ends_with_a_clear_error(client, monkeypatch):
    def run(message, history):
        yield "token", "Max"
        raise assistant.TooSlow

    monkeypatch.setattr(assistant, "run", run)
    r = client.post("/api/chat", json=QUESTION)
    assert events(r)[-1] == ("error", {"detail": chat.SLOW_MESSAGE})


def test_assistant_gives_up_after_its_deadline(monkeypatch):
    def never(*args, **kwargs):
        raise AssertionError("Gemini should not be called after the deadline")

    monkeypatch.setattr(llm, "chat_client", never)
    with pytest.raises(assistant.TooSlow):
        list(assistant.run("Who won?", [], deadline=-1))


def test_each_visitor_gets_a_few_questions_per_window(client, answer):
    for _ in range(chat.PER_VISITOR):
        assert client.post("/api/chat", json=QUESTION).status_code == 200
    r = client.post("/api/chat", json=QUESTION)
    assert r.status_code == 429
    assert "Try again in 10 min" in r.json()["detail"]


def test_signed_in_users_have_their_own_limit(client, answer, database):
    for _ in range(chat.PER_VISITOR):  # a guest on the same IP uses up the IP's questions
        client.post("/api/chat", json=QUESTION)
    assert client.post("/api/chat", json=QUESTION).status_code == 429
    headers = sign_up(client)
    assert client.post("/api/chat", json=QUESTION, headers=headers).status_code == 200


def test_daily_limit_for_the_whole_site(client, answer, monkeypatch):
    monkeypatch.setattr(config, "CHAT_DAILY_LIMIT", 2)
    monkeypatch.setattr(chat, "PER_VISITOR", 100)
    assert client.post("/api/chat", json=QUESTION).status_code == 200
    assert client.post("/api/chat", json=QUESTION).status_code == 200
    r = client.post("/api/chat", json=QUESTION)
    assert r.status_code == 429
    assert "for today" in r.json()["detail"]


def test_rulebook_search_does_not_wait_minutes_for_embeddings(monkeypatch):
    seen = {}

    def embed(texts, task_type, quick=False):
        seen["quick"] = quick
        raise RuntimeError("stop here")

    monkeypatch.setattr(llm, "embed", embed)
    with pytest.raises(RuntimeError):
        rag.retrieve("When can DRS be used?")
    assert seen["quick"] is True
