"""GET /api/media/headshots: driver photos, {driver code: image URL}.

The photos are formula1.com's, as OpenF1 lists them for each session (2023 onwards).
We only pass on the links; browsers load the images from formula1.com. Codes
are the link to Jolpica: its driver "code" is OpenF1's "name_acronym".
"""

import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app import openf1

router = APIRouter(prefix="/api/media", tags=["media"])
log = logging.getLogger(__name__)

FIRST_YEAR = 2023  # OpenF1's first season
CACHE_SECONDS = 12 * 3600
_cache: dict = {"at": 0.0, "data": None}


async def _season_headshots(year: int, current: bool) -> dict[str, str]:
    """Photos of everyone in the first and the last race held this year (the last one wins)."""
    sessions = await openf1.get("sessions", refresh=current, year=year, session_name="Race")
    now = datetime.now(timezone.utc).isoformat()
    held = sorted((s for s in sessions if s.get("date_start", "") <= now), key=lambda s: s["date_start"])
    found: dict[str, str] = {}
    for session in [held[0], held[-1]] if held else []:
        for d in await openf1.get("drivers", session_key=session["session_key"]):
            if d.get("name_acronym") and d.get("headshot_url"):
                found[d["name_acronym"]] = d["headshot_url"]
    return found


async def headshots() -> dict[str, str]:
    this_year = datetime.now(timezone.utc).year
    found: dict[str, str] = {}
    for year in range(FIRST_YEAR, this_year + 1):  # newer seasons overwrite older photos
        found.update(await _season_headshots(year, current=year == this_year))
    return found


@router.get("/headshots")
async def driver_headshots() -> dict[str, str]:
    if _cache["data"] is not None and time.monotonic() - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]
    try:
        data = await headshots()
    except HTTPException as e:  # photos are a nice-to-have: never break a page over them
        log.warning("No driver photos from OpenF1: %s", e.detail)
        return _cache["data"] or {}
    _cache.update(at=time.monotonic(), data=data)
    return data
