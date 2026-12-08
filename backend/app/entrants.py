"""Who is racing in a season: the drivers and teams players can pick."""

from app import jolpica


async def season_drivers(year: int) -> list[dict]:
    """The season's drivers (Jolpica lists them once the season's entry is known).
    Before that, early in the year, last season's drivers are the best guess."""
    for y in (year, year - 1):
        data = await jolpica.get(f"{y}/drivers")
        drivers = data["DriverTable"]["Drivers"]
        if drivers:
            return [jolpica.driver(d) for d in drivers]
    return []


async def season_teams(year: int) -> list[dict]:
    for y in (year, year - 1):
        data = await jolpica.get(f"{y}/constructors")
        teams = data["ConstructorTable"]["Constructors"]
        if teams:
            return [jolpica.team(c) for c in teams]
    return []
