"""World champions of every season, for the titles on driver and team pages.

Jolpica can't list a driver's titles in one request (standings need a season), so
the champions of past seasons are kept in data/champions.json, built once by
scripts/build_champions.py. A season that finishes after that file was made is
looked up once and saved in backend/cache/, so new titles appear without
rebuilding the file.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException

from app import config, jolpica

DATA_FILE = Path(__file__).parent / "data" / "champions.json"
NEWER_FILE = config.BACKEND_DIR / "cache" / "champions_newer.json"
KINDS = ("drivers", "constructors")
FIRST_SEASON = {"drivers": 1950, "constructors": 1958}  # the constructors' title began in 1958


def _read(path: Path) -> dict:
    if not path.exists():
        return {kind: {} for kind in KINDS}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {kind: data.get(kind, {}) for kind in KINDS}


async def season_over(year: int) -> bool:
    """True once every race of the season has been run and is in the standings."""
    races = (await jolpica.get(str(year)))["RaceTable"]["Races"]
    if not races or races[-1]["date"] >= datetime.now(UTC).date().isoformat():
        return False
    lists = (await jolpica.get(f"{year}/driverStandings"))["StandingsTable"]["StandingsLists"]
    return bool(lists) and int(lists[0]["round"]) == int(races[-1]["round"])


async def champion(kind: str, year: int) -> str | None:
    """The driverId or constructorId that won the season's title."""
    if kind == "drivers":
        lists = (await jolpica.get(f"{year}/driverStandings/1"))["StandingsTable"]["StandingsLists"]
        return lists[0]["DriverStandings"][0]["Driver"]["driverId"] if lists else None
    lists = (await jolpica.get(f"{year}/constructorStandings/1"))["StandingsTable"]["StandingsLists"]
    return lists[0]["ConstructorStandings"][0]["Constructor"]["constructorId"] if lists else None


async def _champions(kind: str) -> dict[str, str]:
    known = _read(DATA_FILE)
    newer = _read(NEWER_FILE)
    seasons = {**known[kind], **newer[kind]}
    last = max((int(y) for y in seasons), default=FIRST_SEASON[kind] - 1)
    # Seasons finished since: normally none, or the one that just ended
    for year in range(last + 1, datetime.now(UTC).year + 1):
        if not await season_over(year):
            break
        winner = await champion(kind, year)
        if not winner:
            break
        seasons[str(year)] = newer[kind][str(year)] = winner
        NEWER_FILE.parent.mkdir(parents=True, exist_ok=True)
        NEWER_FILE.write_text(json.dumps(newer), encoding="utf-8")
    return seasons


async def titles(kind: str, entity_id: str) -> list[int] | None:
    """The seasons a driver (kind "drivers") or team ("constructors") was champion,
    or None if a new season's champion couldn't be looked up."""
    try:
        seasons = await _champions(kind)
    except HTTPException:
        return None
    return sorted(int(year) for year, winner in seasons.items() if winner == entity_id)
