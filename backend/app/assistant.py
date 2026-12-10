"""The Formula Hub assistant: Gemini with tools (rulebook search + live F1 data).

How one question is answered (the "tool-calling loop"):
  1. Send the conversation + tool declarations to Gemini.
  2. Gemini either answers in text (streamed to the user, done), or asks to
     call one or more tools, e.g. get_driver_standings(season="current").
  3. We run those tools, send the results back, and go to 1.
Gemini decides which tools it needs, so one question can mix data and rules.

When CHAT_MODEL is busy or out of quota, the question starts again on the lighter
GEMINI_BACKUP_MODEL (llm.chat_models), as long as no words have been sent yet.
"""

import logging
import time
from collections.abc import Iterator
from datetime import date
from typing import Any

from google.genai import types

from app import llm, tools

MAX_ROUNDS = 5  # tool-call rounds per question, so a confused model can't loop forever
DEADLINE = 75  # seconds per question: past this, give up with a clear message

log = logging.getLogger(__name__)


class TooSlow(TimeoutError):
    """The question took longer than DEADLINE."""

SYSTEM_PROMPT = """You are the Formula Hub assistant. You help fans with Formula 1 rules and data.
Today is {today}; the current season is {year}.

Tools:
- search_regulations: the official FIA 2026 F1 Regulations.
- get_driver_standings, get_constructor_standings, get_race_results, get_season_calendar: \
live championship data.

Rules:
- For ANY question about rules, penalties, procedures, points or car specifications, call \
search_regulations first (rephrase and search again if the excerpts don't fit). Answer rules \
only from the returned excerpts and cite the article in square brackets exactly as numbered, \
e.g. [B1.6.4] or [C4.1].
- For results, standings, winners and the calendar, use the data tools. Never answer facts \
about races, drivers or teams from memory. Say how fresh the data is (e.g. "after round 22").
- For championship maths ("can X still win?"), get the standings and the calendar (remaining \
races and sprint weekends) and the points system from search_regulations, then show the \
calculation briefly.
- If the tools don't give you the answer, say so plainly. Never guess.
- Only help with Formula 1. Politely decline anything else.
- Keep answers short and friendly: the direct answer first, then key details as a short list \
if useful. Explain jargon briefly.
"""


def _system_prompt() -> str:
    today = date.today()
    return SYSTEM_PROMPT.format(today=today.isoformat(), year=today.year)


def _history_contents(history: list[dict]) -> list[types.Content]:
    return [
        types.Content(
            role="user" if turn["role"] == "user" else "model",
            parts=[types.Part(text=turn["content"])],
        )
        for turn in history
    ]


def run(message: str, history: list[dict], deadline: float = DEADLINE) -> Iterator[tuple[str, Any]]:
    """Answer one question. Yields (event, data) pairs for the chat stream:
    ("tool", {name, label}), ("sources", [...]), ("token", "text").
    Raises TooSlow once `deadline` seconds have passed."""
    give_up_at = time.monotonic() + deadline
    if time.monotonic() > give_up_at:
        raise TooSlow
    sources: dict[tuple, dict] = {}  # regulation articles found so far, for citation chips
    shown: set[str] = set()  # tool labels already sent, so a restart doesn't repeat them
    answered = False  # once words are on screen, a restart would repeat them: no backup then

    models = llm.chat_models()
    for i, (model, client) in enumerate(models):
        try:
            for event, data in _answer(model, client, message, history, give_up_at, sources):
                if event == "tool":
                    if data["label"] in shown:
                        continue
                    shown.add(data["label"])
                elif event == "token":
                    answered = True
                yield event, data
            return
        except TooSlow:
            raise
        except Exception as e:  # busy (503), out of quota (429), timed out: try the next model
            if answered or i == len(models) - 1:
                raise
            log.warning("Ask AI: %s failed (%s); trying %s", model, str(e)[:120], models[i + 1][0])


def _answer(
    model: str, client, message: str, history: list[dict], give_up_at: float, sources: dict
) -> Iterator[tuple[str, Any]]:
    """The tool-calling loop on one model."""

    def check_time():
        if time.monotonic() > give_up_at:
            raise TooSlow

    contents = _history_contents(history)
    contents.append(types.Content(role="user", parts=[types.Part(text=message)]))
    config = types.GenerateContentConfig(
        system_instruction=_system_prompt(),
        tools=tools.TOOLS,
        temperature=0.2,
        # We run the tools ourselves (the loop below), not the SDK
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    for _ in range(MAX_ROUNDS):
        check_time()
        calls: list[types.FunctionCall] = []
        model_parts: list[types.Part] = []

        stream = client.models.generate_content_stream(model=model, contents=contents, config=config)
        for chunk in stream:
            check_time()
            if not chunk.candidates or not chunk.candidates[0].content:
                continue
            for part in chunk.candidates[0].content.parts or []:
                # Keep every part (incl. thought signatures, which Gemini 3 models
                # require when we send their turn back)
                model_parts.append(part)
                if part.function_call:
                    calls.append(part.function_call)
                elif part.text and not part.thought:
                    yield "token", part.text

        if not calls:
            return  # Gemini answered in text: done

        # Gemini asked for tools: run them and send the results back
        contents.append(types.Content(role="model", parts=model_parts))
        responses = []
        for call in calls:
            check_time()
            args = dict(call.args or {})
            yield "tool", {"name": call.name, "label": tools.describe(call.name, args)}
            result, found = tools.execute(call.name, args)
            if found:
                for s in found:
                    sources.setdefault((s["article"], s["page"]), s)
                yield "sources", list(sources.values())
            responses.append(
                types.Part.from_function_response(name=call.name, response=result, id=call.id)
            )
        contents.append(types.Content(role="user", parts=responses))

    yield "token", "\n\nSorry, I needed too many lookups for that one. Try a narrower question."
