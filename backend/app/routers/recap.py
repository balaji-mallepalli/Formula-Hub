"""GET /api/recap/{year}/{round}: a short AI-written summary of a race.

Written once per race (see app/race_recap.py for what the model is given) and
saved in Postgres, so the free AI quota is spent once per race, not per visit.
"""

import asyncio
import logging
import time
from datetime import UTC, datetime

import psycopg
from fastapi import APIRouter, HTTPException, Path
from psycopg_pool import PoolTimeout

from app import config, db, jolpica, openf1, race_events, race_recap, writer
from app.routers.calendar import _fetch_season
from app.routers.results import race_results
from app.routers.standings import _standings_list
from app.routers.strategy import _find_session_key

router = APIRouter(prefix="/api/recap", tags=["recap"])
log = logging.getLogger(__name__)

STORE_ENABLED = True  # main.py turns this off when the database isn't there
_memory: dict[tuple[int, int], dict] = {}  # recaps when the database is off
_locks: dict[tuple[int, int], asyncio.Lock] = {}
_today = {"day": None, "count": 0}


# --- saved recaps ---------------------------------------------------------------------------


def _db_load(key: tuple[int, int]) -> dict | None:
    row = db.fetch_one(
        "SELECT text, model, created_at FROM race_recaps WHERE season = %s AND round = %s AND version = %s",
        (*key, race_recap.VERSION),
    )
    return row and {"text": row["text"], "model": row["model"], "generated_at": row["created_at"].isoformat()}


def _db_save(key: tuple[int, int], recap: dict) -> None:
    db.execute(
        """INSERT INTO race_recaps (season, round, version, model, created_at, text)
           VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
        (*key, race_recap.VERSION, recap["model"], recap["generated_at"], recap["text"]),
    )


async def _load(key: tuple[int, int]) -> dict | None:
    if STORE_ENABLED:
        try:
            return await asyncio.to_thread(_db_load, key)
        except (psycopg.Error, PoolTimeout) as e:
            log.warning("Race recaps: database unavailable (%s)", e)
    return _memory.get(key)


async def _save(key: tuple[int, int], recap: dict) -> None:
    _memory[key] = recap
    if STORE_ENABLED:
        try:
            await asyncio.to_thread(_db_save, key, recap)
        except (psycopg.Error, PoolTimeout) as e:
            log.warning("Race recaps: could not save (%s)", e)


# --- writing a new one ----------------------------------------------------------------------


def _count_new_recap() -> None:
    """Raise 429 once the site has written RECAP_DAILY_LIMIT new recaps today (UTC)."""
    day = datetime.now(UTC).date()
    if _today["day"] != day:
        _today.update(day=day, count=0)
    if _today["count"] >= config.RECAP_DAILY_LIMIT:
        raise HTTPException(429, "New race recaps are paused for today. Try again tomorrow.")
    _today["count"] += 1


async def _race_events(year: int, result: dict) -> list[dict]:
    """The race lap by lap (2023 onwards); empty when OpenF1 has nothing."""
    try:
        session_key = await _find_session_key(year, result["date"])
        messages = await openf1.get("race_control", session_key=session_key)
        pits = await openf1.get("pit", session_key=session_key)
    except HTTPException:
        return []
    return race_events.build(messages, pits, result["results"])


async def _rounds(year: str) -> int | None:
    try:
        return len(await _fetch_season(year)) or None
    except HTTPException:
        return None


async def _standings_after(year: str, rnd: str) -> list[dict]:
    try:
        table = _standings_list(await jolpica.get(f"{year}/{rnd}/driverStandings"))
    except HTTPException:
        return []
    if not table:
        return []
    return [
        {"position": s["positionText"], "points": float(s["points"]), "driver": jolpica.driver(s["Driver"])}
        for s in table["DriverStandings"]
    ]


@router.get("/{year}/{rnd}")
async def race_recap_text(
    year: str = Path(pattern=r"^\d{4}$"),
    rnd: str = Path(pattern=r"^\d{1,2}$"),
):
    key = (int(year), int(rnd))
    saved = await _load(key)
    if saved:
        return saved

    # One writer per race: a second visitor waits for the first one's recap
    async with _locks.setdefault(key, asyncio.Lock()):
        saved = await _load(key)
        if saved:
            return saved
        result = await race_results(year=year, round=rnd)  # 404 before the race has results
        events, standings, rounds = await asyncio.gather(
            _race_events(key[0], result), _standings_after(year, rnd), _rounds(year)
        )
        sheet = race_recap.facts(result, events, standings, rounds)

        _count_new_recap()
        started = time.monotonic()
        try:
            text, model = await asyncio.to_thread(writer.generate, race_recap.SYSTEM, sheet)
        except writer.WriterUnavailable as e:
            _today["count"] -= 1  # nothing was written: don't count it
            raise HTTPException(503, str(e)) from e
        log.info("Race recap %s/%s written by %s in %.1f s", year, rnd, model, time.monotonic() - started)

        recap = {"text": text, "model": model, "generated_at": datetime.now(UTC).isoformat()}
        await _save(key, recap)
        return recap
