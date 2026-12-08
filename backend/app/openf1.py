"""Client for the OpenF1 API (https://openf1.org), with a permanent disk cache.

Used for lap-level data Jolpica doesn't have (tyre stints, pit stops).
- Historical data is free and needs no account.
- BUT while any F1 session is live, OpenF1 blocks all free requests (even
  for past races) with HTTP 401 until ~30 minutes after the session ends.
Data of a finished race never changes, so every response is saved to disk
once and served from there forever. Cached races keep working during
live sessions too.
"""

import json
import re

import httpx
from fastapi import HTTPException

from app.config import BACKEND_DIR

BASE_URL = "https://api.openf1.org/v1"
CACHE_DIR = BACKEND_DIR / "cache" / "openf1"


class LiveSessionLock(HTTPException):
    def __init__(self):
        super().__init__(
            503,
            "OpenF1 pauses free access while an F1 session is live. "
            "Try again about 30 minutes after the session ends.",
        )


async def get(endpoint: str, refresh: bool = False, **params) -> list[dict]:
    """GET {BASE_URL}/{endpoint}?params, cached on disk.

    refresh=True skips the cached copy (and replaces it), for lists that grow
    during a season, like the sessions of a year.
    """
    key = endpoint + "_" + "_".join(f"{k}-{v}" for k, v in sorted(params.items()))
    path = CACHE_DIR / (re.sub(r"[^\w.-]", "_", key) + ".json")
    if not refresh and path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(f"{BASE_URL}/{endpoint}", params=params)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"OpenF1 request failed: {e}") from e
    if r.status_code == 401:
        raise LiveSessionLock()
    if r.status_code == 404:  # OpenF1 answers 404 when nothing matches
        return []
    if r.status_code != 200:
        raise HTTPException(502, f"OpenF1 error {r.status_code}")

    data = r.json()
    if data:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    return data
