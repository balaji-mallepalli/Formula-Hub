from fastapi import APIRouter, HTTPException, Path

from app import jolpica

router = APIRouter(prefix="/api/results", tags=["results"])


def _gap(r: dict, winner_laps: int) -> str | None:
    """Winner: race time. Lead-lap finishers: "+5.123". Lapped: "+1 Lap" (like F1 TV).

    For lapped cars Jolpica's time field isn't a gap to the winner, so we
    count laps down instead. Retired cars get None (the status is shown).
    """
    laps_down = winner_laps - int(r["laps"])
    if r["status"] == "Lapped" or (r["status"].startswith("+") and laps_down > 0):
        return f"+{laps_down} Lap{'s' if laps_down > 1 else ''}"
    return r.get("Time", {}).get("time")


def _result(r: dict, winner_laps: int) -> dict:
    fastest = r.get("FastestLap", {})
    return {
        "position": r["positionText"],  # "1", "2", ... or "R" (retired), "D" (DSQ) etc.
        "number": r["number"],
        "driver": jolpica.driver(r["Driver"]),
        "team": jolpica.team(r["Constructor"]),
        "grid": int(r["grid"]),
        "laps": int(r["laps"]),
        "status": r["status"],
        "time": _gap(r, winner_laps),
        "points": float(r["points"]),
        "fastest_lap": fastest.get("Time", {}).get("time"),
        "fastest_lap_rank": int(fastest["rank"]) if "rank" in fastest else None,
    }


@router.get("/{year}/{round}")
async def race_results(
    year: str = Path(pattern=r"^(\d{4}|current)$"),
    round: str = Path(pattern=r"^(\d{1,2}|last)$"),
):
    """Race results for one round. Use round="last" for the most recent race."""
    data = await jolpica.get(f"{year}/{round}/results")
    races = data["RaceTable"]["Races"]
    if not races:
        raise HTTPException(status_code=404, detail="No results for this race yet.")

    race = races[0]
    winner_laps = int(race["Results"][0]["laps"])
    return {
        "season": int(race["season"]),
        "round": int(race["round"]),
        "name": race["raceName"],
        "circuit": race["Circuit"]["circuitName"],
        "date": race["date"],
        "results": [_result(r, winner_laps) for r in race["Results"]],
    }
