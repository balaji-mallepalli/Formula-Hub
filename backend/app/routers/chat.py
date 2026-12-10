"""POST /api/chat: ask the Formula Hub assistant (rules + live data).

The response is a Server-Sent Events stream, so the answer appears word by word:
    event: tool     data: {"name": ..., "label": "Checked 2026 driver standings"}
    event: sources  data: [{article, heading, section, page, url}, ...]   (rulebook hits)
    event: token    data: "next piece of text"                           (repeated)
    event: done     data: {}
    event: error    data: {"detail": "..."}                              (only on failure)
"""

import json
import time
from datetime import UTC, datetime
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from google.genai import errors
from pydantic import BaseModel, Field

from app import assistant, auth, config, llm

router = APIRouter(prefix="/api/chat", tags=["chat"])

MAX_HISTORY = 6  # earlier messages sent to the model (3 question/answer pairs)

# Each question costs Gemini quota, and the site is public: limit each visitor
# (the account when signed in, otherwise the IP address) and the whole site.
PER_VISITOR = 8
VISITOR_WINDOW = 10 * 60  # seconds
SLOW_MESSAGE = "Ask AI took too long to answer. Try again in a minute."

_asked: dict[str, list[float]] = {}  # visitor -> times of recent questions
_today = {"day": None, "count": 0}


def _check_limits(visitor: str) -> None:
    now = time.monotonic()
    recent = [t for t in _asked.get(visitor, []) if now - t < VISITOR_WINDOW]
    if len(recent) >= PER_VISITOR:
        _asked[visitor] = recent
        wait = int(VISITOR_WINDOW - (now - recent[0])) // 60 + 1
        raise HTTPException(429, f"You've asked a lot of questions. Try again in {wait} min.")

    day = datetime.now(UTC).date()
    if _today["day"] != day:
        _today.update(day=day, count=0)
    if _today["count"] >= config.CHAT_DAILY_LIMIT:
        raise HTTPException(429, "Ask AI has answered all the questions it can for today. Try again tomorrow.")

    _asked[visitor] = [*recent, now]
    _today["count"] += 1


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = []


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("")
def chat(req: ChatRequest, request: Request, user: auth.OptionalUser):
    # The only setup problem that blocks everything. A missing database just
    # makes the rulebook tool report an error; data questions still work.
    try:
        llm.chat_client()
    except llm.NotConfigured as e:
        raise HTTPException(503, str(e)) from e
    _check_limits(f"user:{user['id']}" if user else f"ip:{request.client.host if request.client else '?'}")

    history = [t.model_dump() for t in req.history[-MAX_HISTORY:]]

    def events():
        try:
            for event, data in assistant.run(req.message, history):
                yield _sse(event, data)
            yield _sse("done", {})
        except (assistant.TooSlow, httpx.TimeoutException):
            yield _sse("error", {"detail": SLOW_MESSAGE})
        except errors.APIError as e:
            detail = (
                "The free Gemini quota is used up for the moment. Try again in a minute."
                if e.code == 429
                else f"Gemini error {e.code}: {e.message}"
            )
            yield _sse("error", {"detail": detail})
        except Exception as e:  # the stream has started, so report errors as an event
            yield _sse("error", {"detail": f"{type(e).__name__}: {e}"})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
