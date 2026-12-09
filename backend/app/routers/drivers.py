"""Driver pages: the grid of a season, a driver's career and a driver's season."""

import asyncio

from fastapi import APIRouter, HTTPException

from app import champions, jolpica
from app.careers import CAREER_CACHE, DriverId, Year, career_list, count, drivers_in, entry, weekend_points, weekends
from app.routers.standings import Season, constructor_standings, driver_standings

router = APIRouter(prefix="/api/drivers", tags=["drivers"])


@router.get("/{year}")
async def grid(year: str = Season):
    """The season's drivers grouped by team, in championship order. Before the
    season's first race, last season's grid."""
    drivers, teams = await asyncio.gather(driver_standings(year=year), constructor_standings(year=year))
    season = int(drivers["season"])
    if not drivers["standings"]:
        season -= 1
        drivers, teams = await asyncio.gather(
            driver_standings(year=str(season)), constructor_standings(year=str(season))
        )

    groups = {
        t["team"]["id"]: {"team": t["team"], "position": t["position"], "points": t["points"], "drivers": []}
        for t in teams["standings"]
    }
    for d in drivers["standings"]:
        if not d["team"]:
            continue
        group = groups.setdefault(
            d["team"]["id"], {"team": d["team"], "position": None, "points": None, "drivers": []}
        )
        group["drivers"].append({k: d[k] for k in ("driver", "position", "points", "wins")})
    return {"season": season, "teams": [g for g in groups.values() if g["drivers"]]}


@router.get("/{driver_id}/profile")
async def profile(driver_id: str = DriverId):
    """Who the driver is and their career totals."""
    found = (await jolpica.get(f"drivers/{driver_id}", cache_seconds=CAREER_CACHE))["DriverTable"]["Drivers"]
    if not found:
        raise HTTPException(404, "No driver with this id.")
    d = found[0]

    base = f"drivers/{driver_id}"
    starts, wins, seconds, thirds, poles, fastest_laps, seasons, teams, titles = await asyncio.gather(
        count(f"{base}/results"),
        count(f"{base}/results/1"),
        count(f"{base}/results/2"),
        count(f"{base}/results/3"),
        count(f"{base}/grid/1/results"),
        count(f"{base}/fastest/1/results"),
        career_list(f"{base}/seasons", "SeasonTable", "Seasons"),
        career_list(f"{base}/constructors", "ConstructorTable", "Constructors"),
        champions.titles("drivers", driver_id),
    )
    podiums = None if None in (wins, seconds, thirds) else wins + seconds + thirds
    return {
        "driver": {**jolpica.driver(d), "date_of_birth": d.get("dateOfBirth"), "url": d.get("url")},
        "career": {
            "titles": titles,
            "starts": starts,
            "wins": wins,
            "podiums": podiums,
            "poles": poles,  # started from pole: the grid after penalties
            "fastest_laps": fastest_laps,  # Jolpica has fastest laps from 2004 on
        },
        "seasons": None if seasons is None else [int(s["season"]) for s in seasons],
        "teams": None if teams is None else [jolpica.team(c) for c in teams],
    }


@router.get("/{driver_id}/season/{year}")
async def season(driver_id: str = DriverId, year: str = Year):
    """Every weekend of the driver's season, next to their team-mate's, and the
    team-mate head-to-head. A team change mid-season compares with whoever was the
    team-mate that weekend."""
    base = f"{year}/drivers/{driver_id}"
    results, qualifying, sprints, standings = await asyncio.gather(
        jolpica.get_races(f"{base}/results"),
        jolpica.get_races(f"{base}/qualifying"),
        jolpica.get_races(f"{base}/sprint"),
        driver_standings(year=year),
    )
    mine = weekends(results, qualifying, sprints)
    if not mine:
        raise HTTPException(404, f"This driver didn't race in {year}.")

    entries = {rnd: entry(w, driver_id) for rnd, w in mine.items()}
    team_ids = sorted({e["team"]["id"] for e in entries.values()})
    team_lists = await asyncio.gather(
        *(
            jolpica.get_races(f"{year}/constructors/{t}/{kind}")
            for t in team_ids
            for kind in ("results", "qualifying", "sprint")
        )
    )
    team_weekends = {t: weekends(*team_lists[i * 3 : i * 3 + 3]) for i, t in enumerate(team_ids)}

    rows, head_to_head = [], {}
    for rnd in sorted(mine):
        me = entries[rnd]
        theirs = team_weekends[me["team"]["id"]].get(rnd)
        mates = [i for i in drivers_in(theirs) if i != driver_id] if theirs else []
        mate = entry(theirs, mates[0]) if mates else None
        rows.append({"round": rnd, "name": mine[rnd]["name"], "date": mine[rnd]["date"], **me, "teammate": mate})
        if mate:
            h = head_to_head.setdefault(
                mate["driver"]["id"],
                {"teammate": mate["driver"], "team": me["team"], "weekends": 0,
                 "qualifying": [0, 0], "race": [0, 0], "points": [0.0, 0.0]},
            )
            h["weekends"] += 1
            if me["qualifying"] and mate["qualifying"]:
                h["qualifying"][0 if me["qualifying"] < mate["qualifying"] else 1] += 1
            if me["order"] and mate["order"]:
                h["race"][0 if me["order"] < mate["order"] else 1] += 1
            h["points"][0] += weekend_points(me)
            h["points"][1] += weekend_points(mate)

    standing = next((s for s in standings["standings"] if s["driver"]["id"] == driver_id), None)
    return {
        "season": int(year),
        "standing": standing and {k: standing[k] for k in ("position", "points", "wins")},
        "podiums": sum(1 for r in rows if r["finish"] in ("1", "2", "3")),
        "sprints": any(r["sprint"] for r in rows),
        "races": rows,
        "head_to_head": list(head_to_head.values()),
    }
