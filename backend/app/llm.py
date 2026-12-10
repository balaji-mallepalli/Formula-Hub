"""Gemini client and embeddings (with retry). Chat lives in app/assistant.py."""

import math
import time

from google import genai
from google.genai import errors, types

from app.config import CHAT_MODEL, EMBED_DIM, EMBED_MODEL, GEMINI_API_KEY, GEMINI_BACKUP_MODEL

_client: genai.Client | None = None
_chat_client: genai.Client | None = None
_quick_client: genai.Client | None = None


class NotConfigured(RuntimeError):
    pass


def _check_key() -> None:
    if not GEMINI_API_KEY:
        raise NotConfigured("GEMINI_API_KEY is missing in backend/.env")


def client() -> genai.Client:
    """For embeddings: patient, since ingesting the rulebook can hit rate limits."""
    global _client
    _check_key()
    if _client is None:
        _client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(
                timeout=60_000,  # ms per request
                # The SDK retries rate limits (429) by itself, by default for minutes.
                # Cap it so a chat user gets a clear "quota" message quickly instead.
                retry_options=types.HttpRetryOptions(attempts=3, initial_delay=2, max_delay=15),
            ),
        )
    return _client


def chat_client() -> genai.Client:
    """For answering a user's question: fails fast, since someone is waiting.
    For a streamed answer the timeout also catches a stream that stops sending."""
    global _chat_client
    _check_key()
    if _chat_client is None:
        _chat_client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(
                timeout=30_000,  # ms
                retry_options=types.HttpRetryOptions(attempts=2, initial_delay=1, max_delay=3),
            ),
        )
    return _chat_client


def quick_client() -> genai.Client:
    """For a model with a backup behind it: no retry and a shorter wait, so a busy or
    out-of-quota model hands over to the backup in seconds instead of a minute."""
    global _quick_client
    _check_key()
    if _quick_client is None:
        _quick_client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(
                timeout=25_000,  # ms
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
    return _quick_client


def chat_models() -> list[tuple[str, genai.Client]]:
    """The Gemini models to try in turn, each with the client to call it through:
    CHAT_MODEL, then GEMINI_BACKUP_MODEL (a lighter model, often free when the main one
    is busy or out of quota). Every model but the last fails fast."""
    models = list(dict.fromkeys(m for m in (CHAT_MODEL, GEMINI_BACKUP_MODEL) if m))
    return [(m, chat_client() if i == len(models) - 1 else quick_client()) for i, m in enumerate(models)]


def _normalize(v: list[float]) -> list[float]:
    # Google recommends normalizing embeddings that use fewer than 3072 dims
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _with_retry(fn, attempts: int = 6, max_wait: float = 60):
    """Retry on rate limits (429) and temporary server errors, with backoff."""
    for i in range(attempts):
        try:
            return fn()
        except errors.APIError as e:
            if e.code not in (429, 500, 503) or i == attempts - 1:
                raise
            wait = min(max_wait, 5 * 2**i)
            print(f"  Gemini {e.code}, retrying in {wait}s ...")
            time.sleep(wait)


def embed(texts: list[str], task_type: str, quick: bool = False) -> list[list[float]]:
    """task_type: "RETRIEVAL_DOCUMENT" for chunks, "RETRIEVAL_QUERY" for questions.

    quick=True is for a user's question: one retry after 3 s at most, instead of
    minutes of backoff (fine for ingesting, far too long for someone waiting)."""
    result = _with_retry(
        lambda: (chat_client() if quick else client()).models.embed_content(
            model=EMBED_MODEL,
            contents=texts,
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=EMBED_DIM),
        ),
        attempts=2 if quick else 6,
        max_wait=3 if quick else 60,
    )
    return [_normalize(e.values) for e in result.embeddings]
