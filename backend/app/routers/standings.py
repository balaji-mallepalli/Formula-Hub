import asyncio
import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Path

from app import jolpica
from app.config import BACKEND_DIR
from app.routers.calendar import _fetch_season

router = APIRouter(prefix="/api/standings", tags=["standings"])

PROGRESS_CACHE_DIR = BACKEND_DIR / "cache" / "progress"

# A season is either a 4-digit year or "current"
Season = Path(pattern=r"^(\d{4}|current)$")


def _standings_list(data: dict) -> dict | None:
    lists = data["StandingsTable"]["StandingsLists"]
    return lists[0] if lists else None  # empty before the season's first race


@router.get("/{year}/drivers")
async def driver_standings(year: str = Season):
    data = await jolpica.get(f"{year}/driverStandings")
    table = _standings_list(data)
    if not table:
        return {"season": data["StandingsTable"]["season"], "round": 0, "standings": []}

    return {
        "season": int(table["season"]),
        "round": int(table["round"]),
        "standings": [
            {
                "position": s["positionText"],
                "points": float(s["points"]),
                "wins": int(s["wins"]),
                "driver": jolpica.driver(s["Driver"]),
                # A driver who switched teams mid-season has several; show the latest
                "team": jolpica.team(s["Constructors"][-1]) if s["Constructors"] else None,
            }
            for s in table["DriverStandings"]
        ],
    }


@router.get("/{year}/constructors")
async def constructor_standings(year: str = Season):
    data = await jolpica.get(f"{year}/constructorStandings")
    table = _standings_list(data)
    if not table:
        return {"season": data["StandingsTable"]["season"], "round": 0, "standings": []}

    return {
        "season": int(table["season"]),
        "round": int(table["round"]),
        "standings": [
            {
                "position": s["positionText"],
                "points": float(s["points"]),
                "wins": int(s["wins"]),
                "team": jolpica.team(s["Constructor"]),
            }
            for s in table["ConstructorStandings"]
        ],
    }


# Most points one driver / one team can score at a weekend (2026 rules:
# 25 for a Grand Prix win, 8 for a sprint win; a team's two cars 25 + 18 and 8 + 7)
MAX_RACE = {"drivers": 25, "constructors": 25 + 18}
MAX_SPRINT = {"drivers": 8, "constructors": 8 + 7}


def _contention(totals: dict[str, float], races_left: int, sprints_left: int, kind: str) -> dict:
    """Who can still mathematically win: their points plus everything still
    available reaches the leader's. (A tie goes to countback, so a tie counts as "can win".)"""
    available = races_left * MAX_RACE[kind] + sprints_left * MAX_SPRINT[kind]
    leader = max(totals.values(), default=0)
    return {"available": available, "ids": [k for k, p in totals.items() if p + available >= leader]}


def _progress(races: list[dict], sprints: list[dict], calendar: list[dict],
              official_drivers: list[dict], official_teams: list[dict]) -> dict:
    """Cumulative points after every round, from the race and sprint results."""
    rows_by_round: dict[int, list[dict]] = {}
    for race in races:
        rows_by_round.setdefault(int(race["round"]), []).extend(race.get("Results", []))
    for sprint in sprints:
        rows_by_round.setdefault(int(sprint["round"]), []).extend(sprint.get("SprintResults", []))
    rounds = sorted(rows_by_round)

    names = {r["round"]: r["name"] for r in calendar}
    raced = {int(r["round"]) for r in races}
    sprinted = {int(s["round"]) for s in sprints}

    driver_info: dict[str, dict] = {}
    team_info: dict[str, dict] = {}
    driver_points: dict[str, dict[int, float]] = {}
    team_points: dict[str, dict[int, float]] = {}
    for rnd in rounds:
        for row in rows_by_round[rnd]:
            d, t = jolpica.driver(row["Driver"]), jolpica.team(row["Constructor"])
            driver_info[d["id"]] = {"driver": d, "team": t}  # latest round wins: mid-season moves
            team_info[t["id"]] = t
            points = float(row["points"])
            driver_points.setdefault(d["id"], {}).setdefault(rnd, 0.0)
            driver_points[d["id"]][rnd] += points
            team_points.setdefault(t["id"], {}).setdefault(rnd, 0.0)
            team_points[t["id"]][rnd] += points

    def cumulative(per_round: dict[int, float]) -> list[float]:
        total, out = 0.0, []
        for rnd in rounds:
            total += per_round.get(rnd, 0.0)
            out.append(total)
        return out

    def entries(points: dict, official: list[dict], key, make) -> list[dict]:
        """One entry per driver/team, in championship order. If the official total
        differs (a penalty or exclusion after the race), the difference is put on
        the last round so the line ends where the table does."""
        order = {key(s): i for i, s in enumerate(official)}
        totals = {key(s): s["points"] for s in official}
        out = []
        for k, per_round in points.items():
            line = cumulative(per_round)
            if k in totals and line and abs(totals[k] - line[-1]) > 1e-6:
                line[-1] = totals[k]
            out.append({**make(k), "points": line})
        out.sort(key=lambda e: (order.get(e["_key"], len(order)), -e["points"][-1]))
        for i, e in enumerate(out):
            e["position"] = i + 1
            del e["_key"]
        return out

    official_team = {s["driver"]["id"]: s["team"] for s in official_drivers if s.get("team")}
    drivers = entries(
        driver_points, official_drivers, lambda s: s["driver"]["id"],
        lambda k: {"_key": k, "driver": driver_info[k]["driver"],
                   "team": official_team.get(k, driver_info[k]["team"])},
    )
    constructors = entries(
        team_points, official_teams, lambda s: s["team"]["id"],
        lambda k: {"_key": k, "team": team_info[k]},
    )

    contention = None
    races_left = sum(1 for r in calendar if r["round"] not in raced)
    if rounds and races_left:
        sprints_left = sum(
            1 for r in calendar
            if r["round"] not in sprinted and any(s["name"] == "Sprint" for s in r["sessions"])
        )
        d = _contention({e["driver"]["id"]: e["points"][-1] for e in drivers}, races_left, sprints_left, "drivers")
        c = _contention({e["team"]["id"]: e["points"][-1] for e in constructors}, races_left, sprints_left,
                        "constructors")
        contention = {
            "races_left": races_left,
            "sprints_left": sprints_left,
            "drivers": {"available": d["available"], "ids": d["ids"]},
            "constructors": {"available": c["available"], "ids": c["ids"]},
        }

    return {
        "rounds": [{"round": r, "name": names.get(r), "sprint": r in sprinted} for r in rounds],
        "drivers": drivers,
        "constructors": constructors,
        "contention": contention,
    }


@router.get("/{year}/progress")
async def season_progress(year: str = Path(pattern=r"^\d{4}$")):
    """Points after every round of a season, for the championship chart.

    Worked out from the season's race and sprint results (about 8 requests)
    instead of asking for the standings after each round (about 48). A season
    that finished over a week ago never changes again, so it is saved to disk.
    """
    path = PROGRESS_CACHE_DIR / f"{year}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    races, sprints, calendar, drivers, teams = await asyncio.gather(
        jolpica.get_races(f"{year}/results"),
        jolpica.get_races(f"{year}/sprint"),
        _fetch_season(year),
        driver_standings(year=year),
        constructor_standings(year=year),
    )
    data = {"season": int(year), **_progress(races, sprints, calendar, drivers["standings"], teams["standings"])}

    last_race = calendar[-1]["sessions"][-1]["start"] if calendar else None
    settled = datetime.now(timezone.utc) - timedelta(days=7)
    if data["rounds"] and data["contention"] is None and last_race and last_race < settled.isoformat():
        PROGRESS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    return data
