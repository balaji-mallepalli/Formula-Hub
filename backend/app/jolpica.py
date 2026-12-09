"""Shared client for the Jolpica (Ergast-compatible) F1 API, with a small cache.

Jolpica allows roughly 4 requests/second and 500/hour, so responses are kept
in memory for a few minutes instead of being fetched on every page load.
"""

import asyncio
import time

import httpx
from fastapi import HTTPException

BASE_URL = "https://api.jolpi.ca/ergast/f1"
CACHE_SECONDS = 10 * 60
PAGE_SIZE = 100  # the most Jolpica returns per request
ROW_KEYS = ("Results", "SprintResults", "QualifyingResults")

MIN_SPACING = 0.26  # seconds between request starts: stays under 4 a second
RETRIES = 1  # Jolpica is sometimes slow or briefly down (502); try once more

_cache: dict[str, tuple[float, dict]] = {}
_next_slot = 0.0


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


async def get(path: str, offset: int = 0, limit: int = PAGE_SIZE, cache_seconds: float = CACHE_SECONDS) -> dict:
    """GET {BASE_URL}/{path}.json and return the "MRData" object.

    Jolpica returns at most PAGE_SIZE rows; `offset` asks for a later page.
    `cache_seconds` keeps data that rarely changes (like career totals) for longer.
    """
    now = time.monotonic()
    key = f"{path}@{offset}" if offset else path
    if limit != PAGE_SIZE:
        key += f"#{limit}"
    hit = _cache.get(key)
    if hit and now - hit[0] < cache_seconds:
        return hit[1]

    params = {"limit": limit}
    if offset:
        params["offset"] = offset
    for attempt in range(RETRIES + 1):
        await _wait_for_slot()
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(f"{BASE_URL}/{path}.json", params=params)
                r.raise_for_status()
            break
        except httpx.TimeoutException as e:
            if attempt == RETRIES:
                raise HTTPException(status_code=502, detail="Jolpica took too long to answer.") from e
        except httpx.HTTPStatusError as e:
            if e.response.status_code < 500 or attempt == RETRIES:
                raise HTTPException(status_code=502, detail=f"Jolpica request failed: {e}") from e
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail=f"Jolpica request failed: {e}") from e

    data = r.json()["MRData"]
    _cache[key] = (now, data)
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
