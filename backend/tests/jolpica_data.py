"""Builders for Jolpica-shaped responses (only the fields our code reads)."""

DRIVERS = {
    "ANT": ("antonelli", "Andrea Kimi", "Antonelli", "12", "mercedes", "Mercedes"),
    "VER": ("max_verstappen", "Max", "Verstappen", "3", "red_bull", "Red Bull"),
    "RUS": ("russell", "George", "Russell", "63", "mercedes", "Mercedes"),
    "NOR": ("norris", "Lando", "Norris", "4", "mclaren", "McLaren"),
    "ALO": ("alonso", "Fernando", "Alonso", "14", "aston_martin", "Aston Martin"),
}


def driver(code: str) -> dict:
    driver_id, given, family, number, _, _ = DRIVERS[code]
    return {
        "driverId": driver_id,
        "code": code,
        "permanentNumber": number,
        "givenName": given,
        "familyName": family,
        "nationality": "Somewhere",
    }


def constructor(code: str) -> dict:
    _, _, _, _, team_id, name = DRIVERS[code]
    return {"constructorId": team_id, "name": name}


def result(code: str, position: str, laps: int, status: str = "Finished", time: str | None = None,
           grid: int = 1, points: float = 0, fastest_rank: int | None = None, fastest: str = "1:30.000") -> dict:
    r = {
        "number": DRIVERS[code][3],
        "position": position if position.isdigit() else "20",
        "positionText": position,
        "points": str(points),
        "Driver": driver(code),
        "Constructor": constructor(code),
        "grid": str(grid),
        "laps": str(laps),
        "status": status,
    }
    if time:
        r["Time"] = {"time": time}
    if fastest_rank:
        r["FastestLap"] = {"rank": str(fastest_rank), "Time": {"time": fastest}}
    return r


def race(season: int, rnd: int, date: str, name: str = "Test Grand Prix", results: list | None = None) -> dict:
    r = {
        "season": str(season),
        "round": str(rnd),
        "raceName": name,
        "date": date,
        "time": "13:00:00Z",
        "Qualifying": {"date": date, "time": "10:00:00Z"},  # simplified: same day as the race
        "Circuit": {
            "circuitName": "Test Circuit",
            "Location": {"locality": "Testville", "country": "Testland", "lat": "1.0", "long": "2.0"},
        },
    }
    if results is not None:
        r["Results"] = results
    return r


def race_table(races: list[dict]) -> dict:
    return {"RaceTable": {"Races": races}}


def driver_standings(season: int, rnd: int, rows: list[tuple[str, float, int]]) -> dict:
    """rows: (code, points, wins) in championship order; no rows = season not started."""
    lists = []
    if rows:
        lists = [{
            "season": str(season),
            "round": str(rnd),
            "DriverStandings": [
                {
                    "positionText": str(i + 1),
                    "points": str(points),
                    "wins": str(wins),
                    "Driver": driver(code),
                    "Constructors": [constructor(code)],
                }
                for i, (code, points, wins) in enumerate(rows)
            ],
        }]
    return {"StandingsTable": {"season": str(season), "StandingsLists": lists}}


def constructor_standings(season: int, rnd: int, rows: list[tuple[str, float, int]]) -> dict:
    """rows: (a driver code of the team, points, wins) in championship order."""
    lists = []
    if rows:
        lists = [{
            "season": str(season),
            "round": str(rnd),
            "ConstructorStandings": [
                {"positionText": str(i + 1), "points": str(points), "wins": str(wins), "Constructor": constructor(code)}
                for i, (code, points, wins) in enumerate(rows)
            ],
        }]
    return {"StandingsTable": {"season": str(season), "StandingsLists": lists}}


def drivers_table(codes: list[str]) -> dict:
    return {"DriverTable": {"Drivers": [driver(c) for c in codes]}}


def constructors_table(codes: list[str]) -> dict:
    return {"ConstructorTable": {"Constructors": [constructor(c) for c in codes]}}


def qualifying(season: int, rnd: int, date: str, codes: list[str]) -> dict:
    r = race(season, rnd, date)
    r["QualifyingResults"] = [{"position": str(i + 1), "Driver": driver(c)} for i, c in enumerate(codes)]
    return r
