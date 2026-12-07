"""GET /api/home: everything the home page shows, in one request.

- next_race: the next race weekend with its next session (None between seasons)
- season: where the championship stands, from the latest season that has
  results (so in January, before the new season's first race, it is still
  last year's final result), with the last race's podium and the top of
  both championships
- next_season: the first race of the following season, once its calendar
  is out, for the off-season page
"""

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter

from app.routers.calendar import _fetch_season, next_race
from app.routers.results import race_results
from app.routers.standings import constructor_standings, driver_standings

router = APIRouter(prefix="/api/home", tags=["home"])


async def _season_summary(year: int) -> dict | None:
    drivers = await driver_standings(year=str(year))
    if not drivers["standings"]:
        return None
    # Independent Jolpica requests: fetch them at the same time
    constructors, last, calendar = await asyncio.gather(
        constructor_standings(year=str(year)),
        race_results(year=str(year), round="last"),
        _fetch_season(str(year)),
    )
    rounds = len(calendar)
    fastest = next((r for r in last["results"] if r.get("fastest_lap_rank") == 1), None)
    return {
        "year": year,
        "round": drivers["round"],
        "rounds": rounds,
        "complete": drivers["round"] >= rounds,
        "drivers": drivers["standings"][:5],
        "constructors": constructors["standings"][:3],
        "last_race": {
            "round": last["round"],
            "name": last["name"],
            "circuit": last["circuit"],
            "date": last["date"],
            "podium": last["results"][:3],
            "fastest_lap": (
                {"driver": fastest["driver"], "time": fastest["fastest_lap"]} if fastest else None
            ),
        },
    }


@router.get("")
async def home():
    year = datetime.now(timezone.utc).year
    upcoming, season = await asyncio.gather(next_race(), _season_summary(year))
    upcoming = upcoming if upcoming.get("next_session") else None
    season = season or await _season_summary(year - 1)

    next_season = None
    if season and season["complete"] and not upcoming:
        races = await _fetch_season(str(season["year"] + 1))
        if races:
            first = races[0]
            next_season = {
                "year": first["season"],
                "name": first["name"],
                "locality": first["locality"],
                "country": first["country"],
                "start": first["sessions"][-1]["start"],  # the race itself
            }

    return {"next_race": upcoming, "season": season, "next_season": next_season}
