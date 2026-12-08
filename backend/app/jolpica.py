"""Shared client for the Jolpica (Ergast-compatible) F1 API, with a small cache.

Jolpica allows roughly 4 requests/second and 500/hour, so responses are kept
in memory for a few minutes instead of being fetched on every page load.
"""

import time

import httpx
from fastapi import HTTPException

BASE_URL = "https://api.jolpi.ca/ergast/f1"
CACHE_SECONDS = 10 * 60

_cache: dict[str, tuple[float, dict]] = {}


async def get(path: str) -> dict:
    """GET {BASE_URL}/{path}.json and return the "MRData" object."""
    now = time.monotonic()
    hit = _cache.get(path)
    if hit and now - hit[0] < CACHE_SECONDS:
        return hit[1]

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(f"{BASE_URL}/{path}.json", params={"limit": 100})
            r.raise_for_status()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Jolpica request failed: {e}") from e

    data = r.json()["MRData"]
    _cache[path] = (now, data)
    return data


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
