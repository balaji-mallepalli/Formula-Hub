"""Team pages: a team's history and a team's season."""

import asyncio

from fastapi import APIRouter, HTTPException

from app import champions, jolpica
from app.careers import CAREER_CACHE, TeamId, Year, career_list, count, drivers_in, entry, weekend_points, weekends
from app.routers.standings import constructor_standings

router = APIRouter(prefix="/api/teams", tags=["teams"])


@router.get("/{team_id}/profile")
async def profile(team_id: str = TeamId):
    """The team and its history: titles, seasons, wins, poles, drivers."""
    found = (await jolpica.get(f"constructors/{team_id}", cache_seconds=CAREER_CACHE))["ConstructorTable"][
        "Constructors"
    ]
    if not found:
        raise HTTPException(404, "No team with this id.")
    c = found[0]

    base = f"constructors/{team_id}"
    wins, poles, drivers, seasons, titles = await asyncio.gather(
        count(f"{base}/results/1"),
        count(f"{base}/grid/1/results"),
        count(f"{base}/drivers"),
        career_list(f"{base}/seasons", "SeasonTable", "Seasons"),
        champions.titles("constructors", team_id),
    )
    return {
        "team": {**jolpica.team(c), "nationality": c.get("nationality"), "url": c.get("url")},
        "history": {"titles": titles, "wins": wins, "poles": poles, "drivers": drivers},
        "seasons": None if seasons is None else [int(s["season"]) for s in seasons],
    }


@router.get("/{team_id}/season/{year}")
async def season(team_id: str = TeamId, year: str = Year):
    """Every weekend of the team's season, with both cars, and its drivers' points."""
    base = f"{year}/constructors/{team_id}"
    results, qualifying, sprints, standings = await asyncio.gather(
        jolpica.get_races(f"{base}/results"),
        jolpica.get_races(f"{base}/qualifying"),
        jolpica.get_races(f"{base}/sprint"),
        constructor_standings(year=year),
    )
    team_weekends = weekends(results, qualifying, sprints)
    if not team_weekends:
        raise HTTPException(404, f"This team didn't race in {year}.")

    rows, drivers = [], {}
    for rnd in sorted(team_weekends):
        w = team_weekends[rnd]
        cars = [entry(w, i) for i in drivers_in(w)]
        cars.sort(key=lambda e: (e["order"] is None, e["order"] or 0))  # race order
        for car in cars:
            d = drivers.setdefault(car["driver"]["id"], {"driver": car["driver"], "weekends": 0, "points": 0.0})
            d["weekends"] += 1
            d["points"] += weekend_points(car)
        rows.append({
            "round": rnd,
            "name": w["name"],
            "date": w["date"],
            "cars": cars,
            "points": sum(weekend_points(car) for car in cars),
        })

    standing = next((s for s in standings["standings"] if s["team"]["id"] == team_id), None)
    return {
        "season": int(year),
        "standing": standing and {k: standing[k] for k in ("position", "points", "wins")},
        "sprints": any(car["sprint"] for r in rows for car in r["cars"]),
        "drivers": sorted(drivers.values(), key=lambda d: -d["points"]),
        "races": rows,
    }
