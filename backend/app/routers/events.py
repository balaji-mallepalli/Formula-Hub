"""GET /api/events/{year}/{round}: the race lap by lap (see app/race_events.py)."""

from fastapi import APIRouter, Path

from app import openf1, race_events
from app.routers.results import race_results
from app.routers.strategy import _find_session_key

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("/{year}/{rnd}")
async def race_events_timeline(
    year: str = Path(pattern=r"^\d{4}$"),
    rnd: str = Path(pattern=r"^\d{1,2}$"),
):
    result = await race_results(year=year, round=rnd)
    session_key = await _find_session_key(int(year), result["date"])
    messages = await openf1.get("race_control", session_key=session_key)
    pits = await openf1.get("pit", session_key=session_key)
    return {
        "season": result["season"],
        "round": result["round"],
        "name": result["name"],
        "total_laps": result["results"][0]["laps"],
        "drivers": {
            r["number"]: {
                "id": r["driver"]["id"], "code": r["driver"]["code"], "name": r["driver"]["name"], "team": r["team"],
            }
            for r in result["results"]
        },
        "events": race_events.build(messages, pits, result["results"]),
    }
