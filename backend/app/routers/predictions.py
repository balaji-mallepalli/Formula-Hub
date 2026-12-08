"""The predictions game: pick the podium, pole and fastest lap before qualifying.

Scoring (max 45 a race):
  - podium: 10 for a driver in the exact place, 5 for a podium driver in the wrong place
  - 5 bonus for the exact podium
  - 5 for pole, 5 for fastest lap
Scores aren't stored: they come from the (cached) results each time, so a
penalty after the race re-scores everyone automatically.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Path
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from app import auth, db, jolpica
from app.entrants import season_drivers
from app.routers.calendar import _fetch_season
from app.routers.standings import driver_standings

router = APIRouter(prefix="/api/predictions", tags=["predictions"])

PICKS = ("p1", "p2", "p3", "pole", "fastest_lap")
PODIUM = ("p1", "p2", "p3")
EXACT, ON_PODIUM, BONUS, POLE, FASTEST = 10, 5, 5, 5, 5

Year = Path(pattern=r"^\d{4}$")
Round = Path(pattern=r"^\d{1,2}$")


def _now() -> datetime:
    return datetime.now(UTC)


class Picks(BaseModel):
    p1: str
    p2: str
    p3: str
    pole: str
    fastest_lap: str


# --- scoring ---------------------------------------------------------------------------------


def score(picks: dict, outcome: dict) -> dict:
    """Points for each pick against what happened. `outcome` has the same keys as the
    picks (driver ids); a missing value (e.g. no qualifying data) scores nothing."""
    podium = [outcome.get(k) for k in PODIUM]
    points = {}
    for i, key in enumerate(PODIUM):
        pick = picks.get(key)
        points[key] = EXACT if pick == podium[i] else ON_PODIUM if pick in podium else 0
    points["bonus"] = BONUS if all(points[k] == EXACT for k in PODIUM) else 0
    points["pole"] = POLE if outcome.get("pole") and picks.get("pole") == outcome["pole"] else 0
    points["fastest_lap"] = (
        FASTEST if outcome.get("fastest_lap") and picks.get("fastest_lap") == outcome["fastest_lap"] else 0
    )
    return {"total": sum(points.values()), "points": points}


def _outcome(race: dict | None, qualifying: dict | None) -> dict | None:
    """What happened at a race, as driver ids; None until the race has results."""
    rows = (race or {}).get("Results") or []
    if not rows:
        return None
    fastest = next((r for r in rows if r.get("FastestLap", {}).get("rank") == "1"), None)
    quali = (qualifying or {}).get("QualifyingResults") or []
    return {
        "p1": rows[0]["Driver"]["driverId"],
        "p2": rows[1]["Driver"]["driverId"] if len(rows) > 1 else None,
        "p3": rows[2]["Driver"]["driverId"] if len(rows) > 2 else None,
        "pole": quali[0]["Driver"]["driverId"] if quali else None,
        "fastest_lap": fastest["Driver"]["driverId"] if fastest else None,
    }


# --- race details ----------------------------------------------------------------------------


async def _race(year: int, rnd: int) -> dict:
    race = next((r for r in await _fetch_season(str(year)) if r["round"] == rnd), None)
    if not race:
        raise HTTPException(404, "No such race.")
    return race


def _lock_time(race: dict) -> str:
    """Picks close when qualifying starts (or the race, for a weekend without a listed qualifying)."""
    quali = next((s for s in race["sessions"] if s["name"] == "Qualifying"), None)
    return (quali or race["sessions"][-1])["start"]


def _is_locked(race: dict) -> bool:
    return _now() >= datetime.fromisoformat(_lock_time(race))


async def _entrants(year: int) -> list[dict]:
    """Drivers to pick from: the current grid, i.e. the drivers of the season's latest
    race (or last season's final race, before a new season starts), each with their
    team, in championship order."""
    for y in (year, year - 1):
        last = (await jolpica.get(f"{y}/last/results"))["RaceTable"]["Races"]
        if last:
            grid = [{**jolpica.driver(r["Driver"]), "team": jolpica.team(r["Constructor"])}
                    for r in last[0]["Results"]]
            standings = (await driver_standings(year=str(y)))["standings"]
            break
    else:  # no race results at all: Jolpica's driver list for the season
        grid = [{**d, "team": None} for d in await season_drivers(year)]
        standings = []
    order = {s["driver"]["id"]: i for i, s in enumerate(standings)}
    grid.sort(key=lambda d: (order.get(d["id"], len(order)), d["name"]))
    return grid


async def _round_outcome(year: int, rnd: int) -> dict | None:
    race = (await jolpica.get(f"{year}/{rnd}/results"))["RaceTable"]["Races"]
    if not race:
        return None
    quali = (await jolpica.get(f"{year}/{rnd}/qualifying"))["RaceTable"]["Races"]
    return _outcome(race[0], quali[0] if quali else None)


def _picks(row: dict) -> dict:
    return {k: row[k] for k in PICKS}


# --- endpoints -------------------------------------------------------------------------------


@router.get("/next")
async def next_race():
    """The race to predict now: the next one still to run. Between seasons, that's next
    year's opener once its calendar is out, otherwise the season's last race."""
    year = _now().year
    races = await _fetch_season(str(year))
    now = _now().isoformat()
    upcoming = next((r for r in races if r["sessions"][-1]["start"] > now), None)
    if upcoming:
        return {"season": year, "round": upcoming["round"]}
    following = await _fetch_season(str(year + 1))
    if following:
        return {"season": year + 1, "round": following[0]["round"]}
    if races:
        return {"season": year, "round": races[-1]["round"]}
    raise HTTPException(404, "No races found.")


@router.get("/{year}/leaderboard")
async def leaderboard(user: auth.OptionalUser, year: str = Year):
    season = int(year)
    rows = await run_in_threadpool(
        db.fetch_all,
        """SELECT p.*, u.name FROM predictions p JOIN users u ON u.id = p.user_id
           WHERE p.season = %s ORDER BY p.round""",
        (season,),
    )
    if not rows:
        return {"season": season, "rounds": [], "players": []}

    races = {int(r["round"]): r for r in await jolpica.get_races(f"{year}/results")}
    qualifying = {int(q["round"]): q for q in await jolpica.get_races(f"{year}/qualifying")}
    outcomes = {rnd: _outcome(race, qualifying.get(rnd)) for rnd, race in races.items()}

    players: dict[int, dict] = {}
    for row in rows:
        p = players.setdefault(row["user_id"], {
            "name": row["name"],
            "me": bool(user and user["id"] == row["user_id"]),
            "total": 0,
            "played": 0,
            "scores": {},
        })
        outcome = outcomes.get(row["round"])
        if outcome:  # rounds still to run don't count yet
            points = score(_picks(row), outcome)["total"]
            p["scores"][row["round"]] = points
            p["total"] += points
            p["played"] += 1

    ranked = sorted(players.values(), key=lambda p: (-p["total"], p["played"], p["name"].lower()))
    for i, p in enumerate(ranked):
        # Players level on points share a rank
        p["rank"] = ranked[i - 1]["rank"] if i and p["total"] == ranked[i - 1]["total"] else i + 1
    calendar = {r["round"]: r["name"] for r in await _fetch_season(year)}
    scored = sorted({rnd for p in ranked for rnd in p["scores"]})
    return {
        "season": season,
        "rounds": [{"round": rnd, "name": calendar.get(rnd)} for rnd in scored],
        "players": [p for p in ranked if p["played"] or p["me"]],
    }


@router.get("/{year}/mine")
async def my_predictions(user: auth.CurrentUser, year: str = Year):
    rows = await run_in_threadpool(
        db.fetch_all, "SELECT * FROM predictions WHERE user_id = %s AND season = %s ORDER BY round",
        (user["id"], int(year)),
    )
    calendar = {r["round"]: r["name"] for r in await _fetch_season(year)}
    out = []
    for row in rows:
        outcome = await _round_outcome(int(year), row["round"])
        out.append({
            "round": row["round"],
            "name": calendar.get(row["round"]),
            "picks": _picks(row),
            "outcome": outcome,
            "score": score(_picks(row), outcome) if outcome else None,
        })
    return {"season": int(year), "predictions": out}


@router.get("/{year}/{rnd}")
async def race_predictions(user: auth.OptionalUser, year: str = Year, rnd: str = Round):
    season, number = int(year), int(rnd)
    race = await _race(season, number)
    locked = _is_locked(race)
    entrants = await _entrants(season)
    # Results only count once the race has started (scores can't appear mid-qualifying)
    started = _now() >= datetime.fromisoformat(race["sessions"][-1]["start"])
    outcome = await _round_outcome(season, number) if started else None

    rows = await run_in_threadpool(
        db.fetch_all,
        """SELECT p.*, u.name FROM predictions p JOIN users u ON u.id = p.user_id
           WHERE p.season = %s AND p.round = %s""",
        (season, number),
    )
    mine = next((r for r in rows if user and r["user_id"] == user["id"]), None)

    players = None
    if locked:  # everyone's picks only once nobody can change theirs
        players = [
            {
                "name": r["name"],
                "me": bool(user and r["user_id"] == user["id"]),
                "picks": _picks(r),
                "score": score(_picks(r), outcome) if outcome else None,
            }
            for r in rows
        ]
        players.sort(key=lambda p: (-(p["score"]["total"] if p["score"] else 0), p["name"].lower()))

    return {
        "season": season,
        "round": number,
        "name": race["name"],
        "locality": race["locality"],
        "country": race["country"],
        "race_start": race["sessions"][-1]["start"],
        "lock_at": _lock_time(race),
        "locked": locked,
        "entrants": entrants,
        "picks": _picks(mine) if mine else None,
        "outcome": outcome,
        "score": score(_picks(mine), outcome) if mine and outcome else None,
        "players": players,
        "count": len(rows),
    }


@router.put("/{year}/{rnd}")
async def save_predictions(body: Picks, user: auth.CurrentUser, year: str = Year, rnd: str = Round):
    season, number = int(year), int(rnd)
    race = await _race(season, number)
    if _is_locked(race):
        raise HTTPException(409, "Predictions for this race are locked: qualifying has started.")
    picks = body.model_dump()
    valid = {d["id"] for d in await _entrants(season)}
    if any(p not in valid for p in picks.values()):
        raise HTTPException(400, "Pick drivers from the current grid.")
    if len({picks[k] for k in PODIUM}) < 3:
        raise HTTPException(400, "Pick three different drivers for the podium.")

    await run_in_threadpool(
        db.execute,
        """INSERT INTO predictions (user_id, season, round, p1, p2, p3, pole, fastest_lap)
           VALUES (%(user)s, %(season)s, %(round)s, %(p1)s, %(p2)s, %(p3)s, %(pole)s, %(fastest_lap)s)
           ON CONFLICT (user_id, season, round) DO UPDATE SET
             p1 = EXCLUDED.p1, p2 = EXCLUDED.p2, p3 = EXCLUDED.p3, pole = EXCLUDED.pole,
             fastest_lap = EXCLUDED.fastest_lap, updated_at = now()""",
        {**picks, "user": user["id"], "season": season, "round": number},
    )
    return {"picks": picks}
