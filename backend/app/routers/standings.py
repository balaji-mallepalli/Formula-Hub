from fastapi import APIRouter, Path

from app import jolpica

router = APIRouter(prefix="/api/standings", tags=["standings"])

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
