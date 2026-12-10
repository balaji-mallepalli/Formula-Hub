"""Shared client for the Jolpica (Ergast-compatible) F1 API, with a cache.

Jolpica allows roughly 4 requests/second and 500/hour from one address, and on a
shared host (Render's free plan) other apps count against the same limit. So:
- answers are kept in memory and in Postgres (the jolpica_cache table), which
  outlives restarts, redeploys and the free plan's sleeps;
- seasons that have ended never change, so they are kept for weeks;
- when Jolpica refuses (429) or is down, the last copy is served, however old.
"""

import asyncio
import logging
import time
from datetime import UTC, datetime

import httpx
import psycopg
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from psycopg_pool import PoolTimeout

from app import db

log = logging.getLogger("uvicorn.error")

BASE_URL = "https://api.jolpi.ca/ergast/f1"
CACHE_SECONDS = 10 * 60
FINISHED_SEASON_SECONDS = 30 * 24 * 3600  # a past season's results don't change
PAGE_SIZE = 100  # the most Jolpica returns per request
ROW_KEYS = ("Results", "SprintResults", "QualifyingResults")

MIN_SPACING = 0.26  # seconds between request starts: stays under 4 a second
RETRIES = 1  # Jolpica is sometimes slow, busy (429) or briefly down (502); try once more
RETRY_WAIT = 2.0  # seconds before that retry, unless Jolpica's Retry-After says less
BUSY = "The F1 data service is busy right now. Try again in a minute."
SLOW = "The F1 data service is taking too long to answer. Try again in a minute."

# The Postgres copy can be switched off (tests, or no database locally). After a
# database error it is skipped for a minute, so a stopped Postgres doesn't slow
# every request down.
STORE_ENABLED = True
STORE_RETRY_SECONDS = 60

_cache: dict[str, tuple[float, dict]] = {}  # key -> (time.time() when fetched, MRData)
_next_slot = 0.0
_store_down_until = 0.0


async def _wait_for_slot() -> None:
    """Space out request starts, so requests made at the same time don't burst
    past the rate limit. (No await between reading and moving the slot, so two
    tasks can never take the same one.)"""
    global _next_slot
    now = time.monotonic()
    slot = max(now, _next_slot)
    _next_slot = slot + MIN_SPACING
    if slot > now:
        await asyncio.sleep(slot - now)


def fresh_for(path: str, cache_seconds: float) -> float:
    """How long a copy of `path` stays current: weeks for a season that has ended
    (e.g. "2019/results"), otherwise `cache_seconds`."""
    year = path.split("/", 1)[0]
    if year.isdigit() and int(year) < datetime.now(UTC).year:
        return max(cache_seconds, FINISHED_SEASON_SECONDS)
    return cache_seconds


# --- the Postgres copy (blocking, so run in a thread) -----------------------------------


def _db_load(key: str) -> tuple[float, dict] | None:
    row = db.fetch_one(
        "SELECT extract(epoch FROM fetched_at) AS fetched, data FROM jolpica_cache WHERE key = %s", (key,)
    )
    return (float(row["fetched"]), row["data"]) if row else None


def _db_save(key: str, fetched: float, data: dict) -> None:
    db.execute(
        """INSERT INTO jolpica_cache (key, fetched_at, data) VALUES (%s, to_timestamp(%s), %s)
           ON CONFLICT (key) DO UPDATE SET fetched_at = EXCLUDED.fetched_at, data = EXCLUDED.data""",
        (key, fetched, Jsonb(data)),
    )


async def _store(fn, *args):
    """Run _db_load or _db_save; None if the database is off or failing."""
    global _store_down_until
    if not STORE_ENABLED or time.time() < _store_down_until:
        return None
    try:
        return await asyncio.to_thread(fn, *args)
    except (psycopg.Error, PoolTimeout) as e:
        _store_down_until = time.time() + STORE_RETRY_SECONDS
        log.warning("Jolpica cache: database unavailable, using memory only for a minute (%s)", e)
        return None


# --- fetching ------------------------------------------------------------------------------


async def _fetch(path: str, params: dict) -> dict:
    """One answer from Jolpica, retried once if it is slow, busy or briefly down.
    Raises HTTPException with a message fit for the page."""
    for attempt in range(RETRIES + 1):
        await _wait_for_slot()
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(f"{BASE_URL}/{path}.json", params=params)
                r.raise_for_status()
            return r.json()["MRData"]
        except httpx.TimeoutException as e:
            if attempt == RETRIES:
                raise HTTPException(503, SLOW) from e
            wait = RETRY_WAIT
        except httpx.HTTPStatusError as e:
            status = e.response.status_code
            if (status != 429 and status < 500) or attempt == RETRIES:
                log.warning("Jolpica answered %s for %s", status, path)
                raise HTTPException(503 if status == 429 else 502, BUSY) from e
            wait = _retry_after(e.response) if status == 429 else RETRY_WAIT
        except httpx.HTTPError as e:
            log.warning("Jolpica unreachable for %s: %s", path, e)
            raise HTTPException(502, BUSY) from e
        await asyncio.sleep(wait)
    raise AssertionError("unreachable")


def _retry_after(response: httpx.Response) -> float:
    """Jolpica's Retry-After in seconds, capped so a page never hangs for long."""
    try:
        return min(float(response.headers.get("Retry-After", RETRY_WAIT)), 5.0)
    except ValueError:
        return RETRY_WAIT


async def get(path: str, offset: int = 0, limit: int = PAGE_SIZE, cache_seconds: float = CACHE_SECONDS) -> dict:
    """GET {BASE_URL}/{path}.json and return the "MRData" object.

    Jolpica returns at most PAGE_SIZE rows; `offset` asks for a later page.
    `cache_seconds` keeps data that rarely changes (like career totals) for longer.
    Looks in memory, then Postgres, then asks Jolpica; if Jolpica fails, the last
    copy is returned however old, and only without one does the error reach the page.
    """
    key = f"{path}@{offset}" if offset else path
    if limit != PAGE_SIZE:
        key += f"#{limit}"
    keep = fresh_for(path, cache_seconds)
    now = time.time()

    copy = _cache.get(key)
    if copy is None:
        copy = await _store(_db_load, key)
        if copy:
            _cache[key] = copy
    if copy and now - copy[0] < keep:
        return copy[1]

    params = {"limit": limit}
    if offset:
        params["offset"] = offset
    try:
        data = await _fetch(path, params)
    except HTTPException:
        if copy:
            log.warning("Jolpica failed for %s: serving the copy from %.0f min ago", key, (now - copy[0]) / 60)
            return copy[1]
        raise

    _cache[key] = (now, data)
    await _store(_db_save, key, now, data)
    return data


async def count(path: str, cache_seconds: float = CACHE_SECONDS) -> int:
    """How many rows a list has, e.g. "drivers/alonso/results/1" (his wins): one
    small request that only reads the total."""
    data = await get(path, limit=1, cache_seconds=cache_seconds)
    return int(data.get("total", 0))


async def get_races(path: str, cache_seconds: float = CACHE_SECONDS) -> list[dict]:
    """Every race of a paged results list, e.g. "2026/results" (about 500 rows).

    A race whose results run over a page boundary comes back in
    two parts; they are joined again here.
    """
    first = await get(path, cache_seconds=cache_seconds)
    total = int(first.get("total", 0))
    # The other pages at once; _wait_for_slot spaces them out
    rest = await asyncio.gather(
        *(get(path, offset, cache_seconds=cache_seconds) for offset in range(PAGE_SIZE, total, PAGE_SIZE))
    )
    pages = [first, *rest]

    races: dict[int, dict] = {}
    for page in pages:
        for race in page["RaceTable"]["Races"]:
            rnd = int(race["round"])
            # Race, sprint and qualifying lists keep their rows under different keys
            rows_key = next((k for k in ROW_KEYS if k in race), "Results")
            if rnd in races:
                races[rnd][rows_key] = races[rnd].get(rows_key, []) + race.get(rows_key, [])
            else:
                races[rnd] = {**race}  # a copy: the cached page itself must not change
    return [races[rnd] for rnd in sorted(races)]


def driver(d: dict) -> dict:
    """Jolpica Driver object -> the fields the frontend uses."""
    return {
        "id": d["driverId"],
        "code": d.get("code") or d["familyName"][:3].upper(),
        "number": d.get("permanentNumber"),
        "name": f'{d["givenName"]} {d["familyName"]}',
        "nationality": d["nationality"],
    }


def team(c: dict) -> dict:
    """Jolpica Constructor object -> {id, name}."""
    return {"id": c["constructorId"], "name": c["name"]}
