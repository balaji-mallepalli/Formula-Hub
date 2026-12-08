"""Saved Ask AI conversations of signed-in users.

Every query is limited to the signed-in user's own rows, so someone else's
chat id simply isn't found (404).
"""

from typing import Any

from fastapi import APIRouter, HTTPException
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from app import auth, db

router = APIRouter(prefix="/api/chats", tags=["chats"])

TITLE_LENGTH = 60
MAX_MESSAGES = 200


class Conversation(BaseModel):
    # The chat panel's own message objects (role, content, steps, sources ...)
    messages: list[dict[str, Any]] = Field(min_length=1, max_length=MAX_MESSAGES)


def _title(messages: list[dict]) -> str:
    """The first question, shortened."""
    first = next((m.get("content", "") for m in messages if m.get("role") == "user"), "") or "New chat"
    first = " ".join(str(first).split())
    return first if len(first) <= TITLE_LENGTH else first[: TITLE_LENGTH - 1].rstrip() + "…"


def _clean(messages: list[dict]) -> list[dict]:
    # A half-streamed answer is never saved as "still streaming"
    return [{k: v for k, v in m.items() if k != "streaming"} for m in messages]


@router.get("")
def list_chats(user: auth.CurrentUser):
    return db.fetch_all(
        "SELECT id, title, updated_at FROM chats WHERE user_id = %s ORDER BY updated_at DESC LIMIT 100",
        (user["id"],),
    )


@router.post("", status_code=201)
def create_chat(body: Conversation, user: auth.CurrentUser):
    messages = _clean(body.messages)
    return db.fetch_one(
        "INSERT INTO chats (user_id, title, messages) VALUES (%s, %s, %s) RETURNING id, title, updated_at",
        (user["id"], _title(messages), Jsonb(messages)),
    )


@router.get("/{chat_id}")
def get_chat(chat_id: int, user: auth.CurrentUser):
    chat = db.fetch_one(
        "SELECT id, title, messages, updated_at FROM chats WHERE id = %s AND user_id = %s",
        (chat_id, user["id"]),
    )
    if not chat:
        raise HTTPException(404, "Chat not found.")
    return chat


@router.put("/{chat_id}")
def update_chat(chat_id: int, body: Conversation, user: auth.CurrentUser):
    messages = _clean(body.messages)
    chat = db.fetch_one(
        """UPDATE chats SET messages = %s, title = %s, updated_at = now()
           WHERE id = %s AND user_id = %s RETURNING id, title, updated_at""",
        (Jsonb(messages), _title(messages), chat_id, user["id"]),
    )
    if not chat:
        raise HTTPException(404, "Chat not found.")
    return chat


@router.delete("/{chat_id}", status_code=204)
def delete_chat(chat_id: int, user: auth.CurrentUser):
    if not db.execute("DELETE FROM chats WHERE id = %s AND user_id = %s", (chat_id, user["id"])):
        raise HTTPException(404, "Chat not found.")
