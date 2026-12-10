"""The AI writer: Gemini first, then the OpenRouter backup."""

import json

import httpx
import pytest

from app import config, llm, writer


def failing(*args):
    raise RuntimeError("429 RESOURCE_EXHAUSTED")


@pytest.fixture(autouse=True)
def gemini_models(monkeypatch):
    """The two Gemini models, without needing an API key."""
    monkeypatch.setattr(llm, "chat_models", lambda: [(config.CHAT_MODEL, None), (config.GEMINI_BACKUP_MODEL, None)])


def test_gemini_writes_when_it_can(monkeypatch):
    monkeypatch.setattr(writer, "_gemini", lambda model, client, system, prompt: "A recap.")
    assert writer.generate("system", "facts") == ("A recap.", config.CHAT_MODEL)


def test_busy_gemini_tries_its_lighter_model_first(monkeypatch):
    def gemini(model, client, system, prompt):
        if model == config.CHAT_MODEL:
            raise RuntimeError("503 UNAVAILABLE: high demand")
        return "Lite recap."

    monkeypatch.setattr(writer, "_gemini", gemini)
    monkeypatch.setattr(writer, "_openrouter", failing)
    assert writer.generate("system", "facts") == ("Lite recap.", config.GEMINI_BACKUP_MODEL)


def test_busy_gemini_falls_back_to_openrouter(monkeypatch):
    monkeypatch.setattr(writer, "_gemini", failing)
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(writer, "_openrouter", lambda system, prompt: "Backup recap.")
    assert writer.generate("system", "facts") == ("Backup recap.", config.OPENROUTER_MODEL)


def test_without_a_gemini_key_openrouter_still_writes(monkeypatch):
    def no_key():
        raise llm.NotConfigured("GEMINI_API_KEY is missing")

    monkeypatch.setattr(llm, "chat_models", no_key)
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(writer, "_openrouter", lambda system, prompt: "Backup recap.")
    assert writer.generate("system", "facts") == ("Backup recap.", config.OPENROUTER_MODEL)


def test_without_a_backup_key_the_error_is_clear(monkeypatch):
    monkeypatch.setattr(writer, "_gemini", failing)
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "")
    with pytest.raises(writer.WriterUnavailable, match="busy"):
        writer.generate("system", "facts")


def test_when_both_fail_the_writer_is_unavailable(monkeypatch):
    monkeypatch.setattr(writer, "_gemini", failing)
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(writer, "_openrouter", failing)
    with pytest.raises(writer.WriterUnavailable):
        writer.generate("system", "facts")


def test_openrouter_request_and_thinking_removed(monkeypatch):
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "test-key")
    seen = {}

    def answer(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["Authorization"]
        seen["body"] = json.loads(request.content)
        content = "<think>Let me count the laps...</think>\n\nVerstappen won."
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    text = writer._openrouter("Be brief.", "Facts", transport=httpx.MockTransport(answer))
    assert text == "Verstappen won."
    assert seen["auth"] == "Bearer test-key"
    assert seen["body"]["model"] == config.OPENROUTER_MODEL
    assert seen["body"]["messages"][0] == {"role": "system", "content": "Be brief."}


def test_openrouter_errors_raise(monkeypatch):
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "test-key")
    transport = httpx.MockTransport(lambda request: httpx.Response(429, json={"error": "rate limited"}))
    with pytest.raises(RuntimeError, match="429"):
        writer._openrouter("s", "p", transport=transport)
