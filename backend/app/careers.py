"""Shared by the driver and team pages: ids, career counts and race weekends."""

from fastapi import HTTPException, Path

from app import jolpica

# Jolpica ids are lower case words joined by _ or - (e.g. "max_verstappen", "brabham-repco").
# Checked before they go into a Jolpica URL.
DriverId = Path(pattern=r"^[a-z0-9_-]+$", max_length=64)
TeamId = Path(pattern=r"^[a-z0-9_-]+$", max_length=64)
Year = Path(pattern=r"^\d{4}$")

# Career totals change only after a race, so they're kept for longer than other data
CAREER_CACHE = 6 * 60 * 60


async def count(path: str) -> int | None:
    """A career total such as wins, or None when Jolpica couldn't answer (the page
    shows the rest anyway)."""
    try:
        return await jolpica.count(path, cache_seconds=CAREER_CACHE)
    except HTTPException:
        return None


async def career_list(path: str, table: str, rows: str) -> list[dict] | None:
    """A short career list such as a driver's seasons or teams, or None if it failed."""
    try:
        data = await jolpica.get(path, cache_seconds=CAREER_CACHE)
    except HTTPException:
        return None
    return data[table][rows]


ROWS = ("Results", "QualifyingResults", "SprintResults")


def weekends(results: list[dict], qualifying: list[dict], sprints: list[dict]) -> dict[int, dict]:
    """A season's race, qualifying and sprint lists (from jolpica.get_races), joined
    by round: {round: {round, name, date, Results, QualifyingResults, SprintResults}}."""
    out: dict[int, dict] = {}
    for races, key in zip((results, qualifying, sprints), ROWS, strict=True):
        for race in races:
            rnd = int(race["round"])
            weekend = out.setdefault(
                rnd, {"round": rnd, "name": race["raceName"], "date": race["date"], **{k: [] for k in ROWS}}
            )
            weekend[key].extend(race.get(key, []))
    return out


def drivers_in(weekend: dict) -> list[str]:
    """The driver ids in a weekend's lists, in race order first."""
    ids: list[str] = []
    for key in ROWS:
        for row in weekend[key]:
            if row["Driver"]["driverId"] not in ids:
                ids.append(row["Driver"]["driverId"])
    return ids


def entry(weekend: dict, driver_id: str) -> dict | None:
    """One driver's weekend: qualifying, grid, finish, points and sprint."""

    def find(key: str) -> dict | None:
        return next((r for r in weekend[key] if r["Driver"]["driverId"] == driver_id), None)

    race, quali, sprint = find("Results"), find("QualifyingResults"), find("SprintResults")
    any_row = race or quali or sprint
    if not any_row:
        return None
    return {
        "driver": jolpica.driver(any_row["Driver"]),
        "team": jolpica.team(any_row["Constructor"]),
        "qualifying": int(quali["position"]) if quali else None,
        "grid": int(race["grid"]) if race else None,  # 0: started from the pit lane
        # positionText: a number, or R (retired), D (disqualified), W (withdrew), N (not classified)...
        "finish": race["positionText"] if race else None,
        "order": int(race["position"]) if race else None,  # race order, retirements last
        "status": race["status"] if race else None,
        "points": float(race["points"]) if race else 0.0,
        "sprint": {"finish": sprint["positionText"], "points": float(sprint["points"])} if sprint else None,
    }


def weekend_points(e: dict) -> float:
    return e["points"] + (e["sprint"]["points"] if e["sprint"] else 0.0)
