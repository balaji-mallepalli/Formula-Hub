"""POST /api/chat: ask the F1 Hub assistant (rules + live data).

The response is a Server-Sent Events stream, so the answer appears word by word:
    event: tool     data: {"name": ..., "label": "Checked 2026 driver standings"}
    event: sources  data: [{article, heading, section, page, url}, ...]   (rulebook hits)
    event: token    data: "next piece of text"                           (repeated)
    event: done     data: {}
    event: error    data: {"detail": "..."}                              (only on failure)
"""

import json
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from google.genai import errors
from pydantic import BaseModel, Field

from app import assistant, llm

router = APIRouter(prefix="/api/chat", tags=["chat"])

MAX_HISTORY = 6  # earlier messages sent to the model (3 question/answer pairs)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = []


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("")
def chat(req: ChatRequest):
    # The only setup problem that blocks everything. A missing database just
    # makes the rulebook tool report an error; data questions still work.
    try:
        llm.client()
    except llm.NotConfigured as e:
        raise HTTPException(503, str(e)) from e

    history = [t.model_dump() for t in req.history[-MAX_HISTORY:]]

    def events():
        try:
            for event, data in assistant.run(req.message, history):
                yield _sse(event, data)
            yield _sse("done", {})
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
