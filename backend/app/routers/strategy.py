"""GET /api/strategy/{year}/{round}: tyre stints and pit stops for a race.

Finishing order, names and teams come from our Jolpica results; the stints
and pit stops come from OpenF1. They are joined on the car number.
"""

from collections import defaultdict
from datetime import date

from fastapi import APIRouter, HTTPException, Path

from app import openf1
from app.routers.results import race_results

router = APIRouter(prefix="/api/strategy", tags=["strategy"])


async def _find_session_key(year: int, race_date: str) -> int:
    """OpenF1 identifies races by session_key; find it by the race date."""
    return (await _find_race_session(year, race_date))["session_key"]


async def _find_race_session(year: int, race_date: str) -> dict:
    """The OpenF1 race session (incl. its meeting_key) on this date."""

    target = date.fromisoformat(race_date)

    def match(sessions):
        # ±1 day: night races (e.g. Las Vegas) can have a local and UTC date that differ
        return next(
            (s for s in sessions if abs((date.fromisoformat(s["date_start"][:10]) - target).days) <= 1),
            None,
        )

    found = match(await openf1.get("sessions", year=year, session_name="Race"))
    if not found:  # cached list may predate this race: download it again
        found = match(await openf1.get("sessions", refresh=True, year=year, session_name="Race"))
    if not found:
        raise HTTPException(404, "OpenF1 has no data for this race (OpenF1 covers 2023 onwards).")
    return found


@router.get("/{year}/{round}")
async def tyre_strategy(
    year: str = Path(pattern=r"^\d{4}$"),
    round: str = Path(pattern=r"^\d{1,2}$"),
):
    result = await race_results(year=year, round=round)
    session_key = await _find_session_key(int(year), result["date"])

    stints = await openf1.get("stints", session_key=session_key)
    pits = await openf1.get("pit", session_key=session_key)

    stints_by_car = defaultdict(list)
    for s in stints:
        if s.get("lap_start") is None:
            continue
        stints_by_car[str(s["driver_number"])].append(s)

    pits_by_car = defaultdict(list)
    for p in pits:
        pits_by_car[str(p["driver_number"])].append(
            {"lap": p["lap_number"], "pit_lane_time": p.get("pit_duration")}
        )

    total_laps = result["results"][0]["laps"]  # the winner's laps
    drivers = []
    for r in result["results"]:
        car = r["number"]
        car_stints = sorted(stints_by_car[car], key=lambda s: s["stint_number"])
        drivers.append(
            {
                "position": r["position"],
                "driver": r["driver"],
                "team": r["team"],
                "laps": r["laps"],
                "status": r["status"],
                "stints": [
                    {
                        "compound": (s.get("compound") or "UNKNOWN").upper(),
                        "start": s["lap_start"],
                        # Last stint of a retired car can lack an end lap
                        "end": s.get("lap_end") or r["laps"],
                        "tyre_age_at_start": s.get("tyre_age_at_start") or 0,
                    }
                    for s in car_stints
                ],
                "pit_stops": sorted(pits_by_car[car], key=lambda p: p["lap"]),
            }
        )

    return {
        "season": result["season"],
        "round": result["round"],
        "name": result["name"],
        "total_laps": total_laps,
        "drivers": drivers,
    }
