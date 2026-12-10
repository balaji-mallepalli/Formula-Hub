"""Write a piece of text with an AI model: Gemini first, then backups.

For one-off writing jobs (race recaps), not the Ask AI chat, which needs Gemini's
tool calling (app/assistant.py). Tried in turn: CHAT_MODEL, GEMINI_BACKUP_MODEL (a
lighter Gemini model, often free when the main one is overloaded), then any model on
OpenRouter, an
OpenAI-compatible service; by default NVIDIA's Nemotron 3 Ultra, free there with
request limits. (NVIDIA's own free API is a trial for prototyping, not for a
public site.) Without OPENROUTER_API_KEY there is no backup.

Blocking: call it with asyncio.to_thread from async code.
"""

import logging
import re

import httpx
from google.genai import types

from app import config, llm

log = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_TIMEOUT = 90  # seconds: a large free model can be slow
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)


class WriterUnavailable(RuntimeError):
    """No model could write it; the message suits the page."""


def _clean(text: str | None) -> str:
    """Drop a reasoning model's <think>…</think> notes and surrounding space."""
    return _THINK.sub("", text or "").strip()


def _gemini(model: str, client, system: str, prompt: str) -> str:
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system, temperature=0.4),
    )
    return _clean(response.text)


def _openrouter(system: str, prompt: str, transport: httpx.BaseTransport | None = None) -> str:
    with httpx.Client(timeout=OPENROUTER_TIMEOUT, transport=transport) as client:
        r = client.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {config.OPENROUTER_API_KEY}", "X-Title": "Formula Hub"},
            json={
                "model": config.OPENROUTER_MODEL,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": 0.4,
                "reasoning": {"exclude": True},  # we only want the answer, not its working
            },
        )
    if r.status_code != 200:
        raise RuntimeError(f"OpenRouter answered {r.status_code}")
    return _clean(r.json()["choices"][0]["message"]["content"])


def generate(system: str, prompt: str) -> tuple[str, str]:
    """(text, model that wrote it). Raises WriterUnavailable when every model fails."""
    try:
        models = llm.chat_models()
    except llm.NotConfigured:
        models = []  # no Gemini key: straight to OpenRouter
    for model, client in models:
        try:
            text = _gemini(model, client, system, prompt)
            if text:
                return text, model
            log.warning("%s wrote nothing; trying the next writer", model)
        except Exception as e:  # quota (429), overloaded (503), timeouts, no key: try the next one
            log.warning("%s failed (%s); trying the next writer", model, str(e)[:120])

    if not config.OPENROUTER_API_KEY:
        raise WriterUnavailable("The AI writer is busy right now. Try again in a few minutes.")
    try:
        text = _openrouter(system, prompt)
    except Exception as e:
        log.warning("OpenRouter failed too (%s)", e)
        raise WriterUnavailable("The AI writer is busy right now. Try again in a few minutes.") from e
    if not text:
        raise WriterUnavailable("The AI writer is busy right now. Try again in a few minutes.")
    return text, config.OPENROUTER_MODEL
