"""Gemini client and embeddings (with retry). Chat lives in app/assistant.py."""

import math
import time

from google import genai
from google.genai import errors, types

from app.config import EMBED_DIM, EMBED_MODEL, GEMINI_API_KEY

_client: genai.Client | None = None


class NotConfigured(RuntimeError):
    pass


def client() -> genai.Client:
    global _client
    if not GEMINI_API_KEY:
        raise NotConfigured("GEMINI_API_KEY is missing in backend/.env")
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


def _normalize(v: list[float]) -> list[float]:
    # Google recommends normalizing embeddings that use fewer than 3072 dims
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _with_retry(fn, attempts: int = 6):
    """Retry on rate limits (429) and temporary server errors, with backoff."""
    for i in range(attempts):
        try:
            return fn()
        except errors.APIError as e:
            if e.code not in (429, 500, 503) or i == attempts - 1:
                raise
            wait = min(60, 5 * 2**i)
            print(f"  Gemini {e.code}, retrying in {wait}s ...")
            time.sleep(wait)


def embed(texts: list[str], task_type: str) -> list[list[float]]:
    """task_type: "RETRIEVAL_DOCUMENT" for chunks, "RETRIEVAL_QUERY" for questions."""
    result = _with_retry(
        lambda: client().models.embed_content(
            model=EMBED_MODEL,
            contents=texts,
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=EMBED_DIM),
        )
    )
    return [_normalize(e.values) for e in result.embeddings]
