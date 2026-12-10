"""Ask AI's backup model: a busy or out-of-quota Gemini model hands the question to a
lighter one. Gemini is never called: the clients are small fakes."""

import pytest
from google.genai import types

from app import assistant, llm, tools


def chunk(*parts: types.Part) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))]
    )


STANDINGS_CALL = types.Part(function_call=types.FunctionCall(name="get_driver_standings", args={"season": "2026"}))


class FakeClient:
    """A Gemini client whose answers come from a list, one item per request: a list of
    chunks to stream, or an exception to raise (part-way through if it follows chunks)."""

    def __init__(self, *rounds):
        self.models = self
        self.rounds = list(rounds)
        self.requests = 0

    def generate_content_stream(self, model, contents, config):
        self.requests += 1
        for item in self.rounds.pop(0):
            if isinstance(item, Exception):
                raise item
            yield item


@pytest.fixture(autouse=True)
def fake_tools(monkeypatch):
    monkeypatch.setattr(tools, "execute", lambda name, args: ({"standings": "Antonelli 442"}, []))


def ask(monkeypatch, main: FakeClient, backup: FakeClient) -> list:
    monkeypatch.setattr(llm, "chat_models", lambda: [("main", main), ("lite", backup)])
    return list(assistant.run("Who won the title?", []))


def test_main_model_answers_when_it_can(monkeypatch):
    main, backup = FakeClient([chunk(types.Part(text="Antonelli."))]), FakeClient()
    assert ask(monkeypatch, main, backup) == [("token", "Antonelli.")]
    assert backup.requests == 0


def test_busy_main_model_hands_over_to_the_backup(monkeypatch):
    main = FakeClient([RuntimeError("503 UNAVAILABLE")])
    backup = FakeClient([chunk(types.Part(text="Antonelli."))])
    assert ask(monkeypatch, main, backup) == [("token", "Antonelli.")]


def test_backup_restarts_the_question_without_repeating_tool_chips(monkeypatch):
    # The main model looks up the standings, then runs out of quota before answering
    main = FakeClient([chunk(STANDINGS_CALL)], [RuntimeError("429 RESOURCE_EXHAUSTED")])
    backup = FakeClient([chunk(STANDINGS_CALL)], [chunk(types.Part(text="Antonelli."))])
    got = ask(monkeypatch, main, backup)
    assert [e for e, _ in got] == ["tool", "token"]
    assert got[-1] == ("token", "Antonelli.")


def test_no_restart_once_words_are_on_screen(monkeypatch):
    main = FakeClient([chunk(types.Part(text="Anto")), RuntimeError("stream stopped")])
    backup = FakeClient([chunk(types.Part(text="Antonelli."))])
    with pytest.raises(RuntimeError, match="stream stopped"):
        ask(monkeypatch, main, backup)
    assert backup.requests == 0


def test_when_every_model_fails_the_last_error_is_raised(monkeypatch):
    main = FakeClient([RuntimeError("503 UNAVAILABLE")])
    backup = FakeClient([RuntimeError("429 RESOURCE_EXHAUSTED")])
    with pytest.raises(RuntimeError, match="429"):
        ask(monkeypatch, main, backup)


def test_only_models_with_a_backup_fail_fast(monkeypatch):
    monkeypatch.setattr(llm, "chat_client", lambda: "patient")
    monkeypatch.setattr(llm, "quick_client", lambda: "quick")
    monkeypatch.setattr(llm, "CHAT_MODEL", "flash")
    monkeypatch.setattr(llm, "GEMINI_BACKUP_MODEL", "flash-lite")
    assert llm.chat_models() == [("flash", "quick"), ("flash-lite", "patient")]
    monkeypatch.setattr(llm, "GEMINI_BACKUP_MODEL", "")  # no backup: the one model is patient
    assert llm.chat_models() == [("flash", "patient")]
