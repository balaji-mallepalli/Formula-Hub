"""/api/standings/{year}/progress: points after every round, and who can still win."""

import asyncio

from app import jolpica
from app.routers import standings
from app.routers.standings import _contention
from tests.jolpica_data import constructor, constructor_standings, driver_standings, race, race_table, result


def page(races: list[dict], total: int) -> dict:
    return {"total": str(total), **race_table(races)}


def sprint(rnd: int, date: str, rows: list[dict]) -> dict:
    r = race(2026, rnd, date)
    r["SprintResults"] = rows
    return r


def with_sprint_weekend(r: dict) -> dict:
    r["Sprint"] = {"date": r["date"], "time": "11:00:00Z"}
    return r


def scored(code: str, points: float, team_of: str | None = None) -> dict:
    row = result(code, "1", 58, points=points)
    if team_of:  # a driver who moved team mid-season
        row["Constructor"] = constructor(team_of)
    return row


# --- paging ---------------------------------------------------------------------------------


def test_get_races_joins_pages_and_split_races(fake_jolpica, monkeypatch):
    monkeypatch.setattr(jolpica, "PAGE_SIZE", 2)
    r1 = [scored("ANT", 25), scored("VER", 18), scored("RUS", 15)]
    r2 = [scored("VER", 25), scored("ANT", 18), scored("RUS", 15)]
    # 6 rows, 2 per page: round 1 runs over the first page boundary, round 2 over the second
    fake_jolpica["2026/results"] = page([race(2026, 1, "2026-03-08", results=r1[:2])], 6)
    fake_jolpica["2026/results@2"] = page(
        [race(2026, 1, "2026-03-08", results=r1[2:]), race(2026, 2, "2026-03-15", results=r2[:1])], 6
    )
    fake_jolpica["2026/results@4"] = page([race(2026, 2, "2026-03-15", results=r2[1:])], 6)

    races = asyncio.run(jolpica.get_races("2026/results"))

    assert [int(r["round"]) for r in races] == [1, 2]
    assert [row["Driver"]["code"] for row in races[0]["Results"]] == ["ANT", "VER", "RUS"]
    assert [row["Driver"]["code"] for row in races[1]["Results"]] == ["VER", "ANT", "RUS"]
    # The cached first page itself is untouched (it still holds only its own 2 rows)
    assert len(fake_jolpica["2026/results"]["RaceTable"]["Races"][0]["Results"]) == 2


# --- the whole endpoint -----------------------------------------------------------------------
# Round 1: race. Round 2: sprint + race; ALO has moved from Aston Martin to Red Bull.
# Round 3: a sprint weekend still to come.


def mid_season(fake_jolpica, official_ant: float = 50):
    fake_jolpica["2026/results"] = page([
        race(2026, 1, "2026-03-08", results=[
            scored("ANT", 25), scored("VER", 18), scored("ALO", 15), scored("NOR", 1),
        ]),
        race(2026, 2, "2026-03-15", results=[
            scored("VER", 25), scored("ANT", 18), scored("ALO", 15, team_of="VER"),
        ]),
    ], 7)
    fake_jolpica["2026/sprint"] = page([
        sprint(2, "2026-03-14", [scored("VER", 8), scored("ANT", 7), scored("ALO", 6, team_of="VER")]),
    ], 3)
    fake_jolpica["2026"] = race_table([
        race(2026, 1, "2026-03-08", "Australian Grand Prix"),
        with_sprint_weekend(race(2026, 2, "2026-03-15", "Chinese Grand Prix")),
        with_sprint_weekend(race(2026, 3, "2026-03-29", "Japanese Grand Prix")),
    ])
    fake_jolpica["2026/driverStandings"] = driver_standings(2026, 2, [
        ("VER", 51, 1), ("ANT", official_ant, 1), ("ALO", 36, 0), ("NOR", 1, 0),
    ])
    fake_jolpica["2026/constructorStandings"] = constructor_standings(2026, 2, [
        ("VER", 72, 1), ("ANT", 50, 1), ("ALO", 15, 0), ("NOR", 1, 0),
    ])


def by_code(data):
    return {e["driver"]["code"]: e for e in data["drivers"]}


def test_progress_adds_up_points_round_by_round(client, fake_jolpica):
    mid_season(fake_jolpica)
    data = client.get("/api/standings/2026/progress").json()

    assert data["rounds"] == [
        {"round": 1, "name": "Australian Grand Prix", "sprint": False},
        {"round": 2, "name": "Chinese Grand Prix", "sprint": True},
    ]
    drivers = by_code(data)
    assert drivers["ANT"]["points"] == [25, 50]  # race + sprint + race
    assert drivers["VER"]["points"] == [18, 51]
    assert drivers["NOR"]["points"] == [1, 1]  # scored nothing in round 2: the line stays flat
    assert [e["driver"]["code"] for e in data["drivers"]] == ["VER", "ANT", "ALO", "NOR"]
    assert [e["position"] for e in data["drivers"]] == [1, 2, 3, 4]


def test_progress_counts_points_for_the_team_driven_for_at_the_time(client, fake_jolpica):
    mid_season(fake_jolpica)
    data = client.get("/api/standings/2026/progress").json()

    teams = {e["team"]["id"]: e["points"] for e in data["constructors"]}
    assert teams["aston_martin"] == [15, 15]  # ALO's round 1 points stay with Aston Martin
    assert teams["red_bull"] == [18, 18 + 8 + 25 + 6 + 15]  # VER, then VER + ALO
    assert [e["team"]["id"] for e in data["constructors"]] == ["red_bull", "mercedes", "aston_martin", "mclaren"]


def test_progress_ends_on_the_official_total_after_a_penalty(client, fake_jolpica):
    mid_season(fake_jolpica, official_ant=45)  # 5 points taken away after the race
    ant = by_code(client.get("/api/standings/2026/progress").json())["ANT"]
    assert ant["points"] == [25, 45]


def test_progress_says_who_can_still_win(client, fake_jolpica):
    mid_season(fake_jolpica)
    contention = client.get("/api/standings/2026/progress").json()["contention"]

    # Round 3 is left: one Grand Prix and one sprint
    assert (contention["races_left"], contention["sprints_left"]) == (1, 1)
    assert contention["drivers"]["available"] == 25 + 8
    # Leader VER 51: ALO 36 + 33 can still get there, NOR 1 + 33 can't
    assert contention["drivers"]["ids"] == ["max_verstappen", "antonelli", "alonso"]
    assert contention["constructors"]["available"] == 43 + 15
    assert "mclaren" not in contention["constructors"]["ids"]


def test_finished_season_has_no_contention_and_is_saved(client, fake_jolpica):
    fake_jolpica["2025/results"] = page([race(2025, 1, "2025-03-16", results=[scored("NOR", 25)])], 1)
    fake_jolpica["2025/sprint"] = page([], 0)
    fake_jolpica["2025"] = race_table([race(2025, 1, "2025-03-16")])
    fake_jolpica["2025/driverStandings"] = driver_standings(2025, 1, [("NOR", 25, 1)])
    fake_jolpica["2025/constructorStandings"] = constructor_standings(2025, 1, [("NOR", 25, 1)])

    first = client.get("/api/standings/2025/progress").json()
    assert first["contention"] is None
    assert (standings.PROGRESS_CACHE_DIR / "2025.json").exists()

    fake_jolpica.clear()  # a second request must not ask Jolpica again
    assert client.get("/api/standings/2025/progress").json() == first


def test_season_not_started_is_empty(client, fake_jolpica):
    fake_jolpica["2027/results"] = page([], 0)
    fake_jolpica["2027/sprint"] = page([], 0)
    fake_jolpica["2027"] = race_table([race(2027, 1, "2027-03-07")])
    fake_jolpica["2027/driverStandings"] = driver_standings(2027, 0, [])
    fake_jolpica["2027/constructorStandings"] = constructor_standings(2027, 0, [])

    data = client.get("/api/standings/2027/progress").json()
    assert (data["rounds"], data["drivers"], data["contention"]) == ([], [], None)
    assert not (standings.PROGRESS_CACHE_DIR / "2027.json").exists()


# --- contention maths --------------------------------------------------------------------------


def test_contention_includes_a_tie_and_counts_sprints():
    totals = {"leader": 100, "close": 80, "tie": 75, "far": 74}
    assert _contention(totals, races_left=1, sprints_left=0, kind="drivers")["ids"] == ["leader", "close", "tie"]
    with_sprint = _contention(totals, races_left=1, sprints_left=1, kind="drivers")
    assert with_sprint["available"] == 33
    assert with_sprint["ids"] == ["leader", "close", "tie", "far"]
