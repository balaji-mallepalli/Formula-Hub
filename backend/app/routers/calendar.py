from datetime import datetime, timezone

from fastapi import APIRouter

from app import jolpica

router = APIRouter(prefix="/api/calendar", tags=["calendar"])

# Jolpica session keys -> readable names
SESSION_NAMES = {
    "FirstPractice": "Practice 1",
    "SecondPractice": "Practice 2",
    "ThirdPractice": "Practice 3",
    "SprintQualifying": "Sprint Qualifying",
    "Sprint": "Sprint",
    "Qualifying": "Qualifying",
}


def _to_utc(date: str, time: str | None) -> str:
    """Combine Jolpica's date + time fields into one ISO UTC timestamp."""
    return f"{date}T{time or '00:00:00Z'}"


def _simplify(race: dict) -> dict:
    sessions = [
        {"name": label, "start": _to_utc(race[key]["date"], race[key].get("time"))}
        for key, label in SESSION_NAMES.items()
        if key in race
    ]
    sessions.append({"name": "Race", "start": _to_utc(race["date"], race.get("time"))})
    sessions.sort(key=lambda s: s["start"])

    circuit = race["Circuit"]
    return {
        "season": int(race["season"]),
        "round": int(race["round"]),
        "name": race["raceName"],
        "circuit": circuit["circuitName"],
        "locality": circuit["Location"]["locality"],
        "country": circuit["Location"]["country"],
        "lat": float(circuit["Location"]["lat"]),
        "long": float(circuit["Location"]["long"]),
        "sessions": sessions,
    }


async def _fetch_season(year: str) -> list[dict]:
    data = await jolpica.get(year)
    return [_simplify(race) for race in data["RaceTable"]["Races"]]


@router.get("/next")
async def next_race():
    """The next race weekend that hasn't finished yet, with its next session."""
    now = datetime.now(timezone.utc).isoformat()
    for race in await _fetch_season("current"):
        upcoming = [s for s in race["sessions"] if s["start"] > now]
        if upcoming:
            return {**race, "next_session": upcoming[0]}
    return {"message": "Season finished, no upcoming races."}


@router.get("/{year}")
async def season_calendar(year: int):
    """All race weekends of a season, with the winner of each finished race."""
    races = await _fetch_season(str(year))
    # One request for every winner of the season: results filtered to position 1
    data = await jolpica.get(f"{year}/results/1")
    winners = {
        int(r["round"]): {
            "driver": jolpica.driver(r["Results"][0]["Driver"]),
            "team": jolpica.team(r["Results"][0]["Constructor"]),
        }
        for r in data["RaceTable"]["Races"]
        if r.get("Results")
    }
    return [{**race, "winner": winners.get(race["round"])} for race in races]
