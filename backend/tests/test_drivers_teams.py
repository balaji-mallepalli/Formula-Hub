"""Driver and team pages: the grid, careers, seasons and the team-mate head-to-head."""

import json

import pytest
from fastapi import HTTPException

from app import champions, jolpica
from tests.jolpica_data import constructor, driver, driver_standings, constructor_standings, race, result

# Ferrari, Mercedes and so on aren't in the builders' data, so these tests use the
# teams there: Mercedes (ANT, RUS), Red Bull (VER), Aston Martin (ALO).


@pytest.fixture(autouse=True)
def champions_file(tmp_path, monkeypatch):
    data = {"drivers": {"2005": "alonso", "2006": "alonso", "2021": "max_verstappen"},
            "constructors": {"2014": "mercedes", "2015": "mercedes"}}
    path = tmp_path / "champions.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(champions, "DATA_FILE", path)
    monkeypatch.setattr(champions, "NEWER_FILE", tmp_path / "newer.json")

    async def not_over(year):
        return False

    monkeypatch.setattr(champions, "season_over", not_over)


def row(code, position, grid=1, points=0.0, team_of=None, status="Finished"):
    r = result(code, position, 58, status=status, grid=grid, points=points)
    if team_of:  # drove for another team (a mid-season move)
        r["Constructor"] = constructor(team_of)
    return r


def quali(code, position, team_of=None):
    return {"position": str(position), "Driver": driver(code), "Constructor": constructor(team_of or code)}


def weekend(rnd, results=None, qualifying=None, sprint=None):
    """A round's race, qualifying and sprint as the three Jolpica lists hold them."""
    lists = {}
    for key, rows in (("Results", results), ("QualifyingResults", qualifying), ("SprintResults", sprint)):
        r = race(2026, rnd, f"2026-03-{rnd:02d}", f"Grand Prix {rnd}")
        r[key] = rows or []
        lists[key] = r
    return lists


def season_lists(rounds, keep):
    """The race, qualifying and sprint lists of a season, keeping the rows `keep` says."""
    out = {}
    for key, name in (("Results", "results"), ("QualifyingResults", "qualifying"), ("SprintResults", "sprint")):
        races = []
        for w in rounds:
            rows = [r for r in w[key][key] if keep(r)]
            if rows:
                races.append({**w[key], key: rows})
        out[name] = {"RaceTable": {"Races": races}}
    return out


# Mercedes' season: ANT and RUS, a retirement in round 2 and a sprint in round 3
MERCEDES = [
    weekend(1, [row("ANT", "1", 1, 25), row("RUS", "2", 2, 18)], [quali("ANT", 1), quali("RUS", 2)]),
    weekend(
        2,
        [row("ANT", "3", 3, 15), row("RUS", "R", 1, 0, status="Engine")],
        [quali("RUS", 1), quali("ANT", 3)],
    ),
    weekend(
        3,
        [row("RUS", "1", 1, 25), row("ANT", "2", 2, 18)],
        [quali("RUS", 1), quali("ANT", 2)],
        [row("ANT", "1", 1, 8), row("RUS", "3", 3, 6)],
    ),
]


def fake_season(fake_jolpica, rounds, who, path):
    for name, data in season_lists(rounds, who).items():
        fake_jolpica[f"{path}/{name}"] = data


# --- the grid ----------------------------------------------------------------------------


def test_the_grid_groups_drivers_by_team(client, fake_jolpica):
    fake_jolpica["2026/driverStandings"] = driver_standings(2026, 3, [("ANT", 66, 1), ("VER", 50, 1), ("RUS", 49, 1)])
    fake_jolpica["2026/constructorStandings"] = constructor_standings(2026, 3, [("ANT", 115, 2), ("VER", 50, 1)])
    data = client.get("/api/drivers/2026").json()
    assert data["season"] == 2026
    assert [(t["team"]["id"], [d["driver"]["code"] for d in t["drivers"]]) for t in data["teams"]] == [
        ("mercedes", ["ANT", "RUS"]),
        ("red_bull", ["VER"]),
    ]


def test_before_the_first_race_the_grid_is_last_seasons(client, fake_jolpica):
    fake_jolpica["2026/driverStandings"] = driver_standings(2026, 0, [])
    fake_jolpica["2026/constructorStandings"] = constructor_standings(2026, 0, [])
    fake_jolpica["2025/driverStandings"] = driver_standings(2025, 24, [("VER", 400, 9)])
    fake_jolpica["2025/constructorStandings"] = constructor_standings(2025, 24, [("VER", 500, 9)])
    data = client.get("/api/drivers/2026").json()
    assert data["season"] == 2025
    assert data["teams"][0]["drivers"][0]["driver"]["id"] == "max_verstappen"


# --- a driver's career ---------------------------------------------------------------------


def career(fake_jolpica, totals):
    fake_jolpica["drivers/alonso"] = {"DriverTable": {"Drivers": [{**driver("ALO"), "dateOfBirth": "1981-07-29"}]}}
    for path, total in totals.items():
        fake_jolpica[f"drivers/alonso/{path}"] = {"total": str(total)}
    fake_jolpica["drivers/alonso/seasons"] = {"SeasonTable": {"Seasons": [{"season": "2025"}, {"season": "2026"}]}}
    fake_jolpica["drivers/alonso/constructors"] = {"ConstructorTable": {"Constructors": [constructor("ALO")]}}


TOTALS = {"results": 451, "results/1": 32, "results/2": 40, "results/3": 34, "grid/1/results": 22,
          "fastest/1/results": 25}


def test_a_drivers_career_totals_and_titles(client, fake_jolpica):
    career(fake_jolpica, TOTALS)
    data = client.get("/api/drivers/alonso/profile").json()
    assert data["driver"]["name"] == "Fernando Alonso"
    assert data["driver"]["date_of_birth"] == "1981-07-29"
    assert data["career"] == {"titles": [2005, 2006], "starts": 451, "wins": 32, "podiums": 106, "poles": 22,
                              "fastest_laps": 25}
    assert data["seasons"] == [2025, 2026]
    assert data["teams"] == [{"id": "aston_martin", "name": "Aston Martin"}]


def test_a_total_jolpica_couldnt_give_is_null_not_an_error(client, fake_jolpica, monkeypatch):
    career(fake_jolpica, TOTALS)
    real_count = jolpica.count

    async def count(path, cache_seconds=0):
        if path == "drivers/alonso/results/2":
            raise HTTPException(502, "Jolpica request failed")
        return await real_count(path, cache_seconds)

    monkeypatch.setattr(jolpica, "count", count)
    r = client.get("/api/drivers/alonso/profile")
    assert r.status_code == 200
    assert r.json()["career"]["wins"] == 32
    assert r.json()["career"]["podiums"] is None  # needs the second places


def test_unknown_and_malformed_driver_ids(client, fake_jolpica):
    fake_jolpica["drivers/nobody"] = {"DriverTable": {"Drivers": []}}
    assert client.get("/api/drivers/nobody/profile").status_code == 404
    # Only Jolpica-style ids reach a Jolpica URL
    assert client.get("/api/drivers/Alonso%3F/profile").status_code == 422


# --- a driver's season ---------------------------------------------------------------------


def test_a_drivers_season_beside_the_team_mate(client, fake_jolpica):
    fake_season(fake_jolpica, MERCEDES, lambda r: r["Driver"]["code"] == "ANT", "2026/drivers/antonelli")
    fake_season(fake_jolpica, MERCEDES, lambda r: True, "2026/constructors/mercedes")
    fake_jolpica["2026/driverStandings"] = driver_standings(2026, 3, [("ANT", 66, 1), ("RUS", 49, 1)])

    data = client.get("/api/drivers/antonelli/season/2026").json()
    assert data["standing"] == {"position": "1", "points": 66.0, "wins": 1}
    assert data["podiums"] == 3
    assert data["sprints"] is True

    r2 = data["races"][1]
    assert (r2["round"], r2["name"], r2["qualifying"], r2["grid"], r2["finish"]) == (2, "Grand Prix 2", 3, 3, "3")
    assert (r2["teammate"]["driver"]["code"], r2["teammate"]["finish"], r2["teammate"]["status"]) == (
        "RUS", "R", "Engine"
    )
    assert data["races"][2]["sprint"] == {"finish": "1", "points": 8.0}

    [h2h] = data["head_to_head"]
    assert h2h["teammate"]["code"] == "RUS"
    assert h2h["weekends"] == 3
    assert h2h["qualifying"] == [1, 2]  # ahead in round 1 only
    assert h2h["race"] == [2, 1]  # a retirement counts as behind
    assert h2h["points"] == [66.0, 49.0]  # sprint points included


def test_a_mid_season_move_compares_with_each_team_mate(client, fake_jolpica):
    # Alonso starts the season at Aston Martin next to Verstappen, then moves to Mercedes
    rounds = [
        weekend(1, [row("ALO", "4", 4, 12), row("VER", "6", 6, 8, team_of="ALO")],
                [quali("ALO", 4), quali("VER", 6, team_of="ALO")]),
        weekend(2, [row("ANT", "1", 1, 25), row("ALO", "5", 5, 10, team_of="ANT")],
                [quali("ANT", 1), quali("ALO", 5, team_of="ANT")]),
    ]
    fake_season(fake_jolpica, rounds, lambda r: r["Driver"]["code"] == "ALO", "2026/drivers/alonso")
    fake_season(fake_jolpica, rounds, lambda r: r["Constructor"]["constructorId"] == "aston_martin",
                "2026/constructors/aston_martin")
    fake_season(fake_jolpica, rounds, lambda r: r["Constructor"]["constructorId"] == "mercedes",
                "2026/constructors/mercedes")
    fake_jolpica["2026/driverStandings"] = driver_standings(2026, 2, [("ANT", 25, 1), ("ALO", 22, 0)])

    data = client.get("/api/drivers/alonso/season/2026").json()
    assert [(r["team"]["id"], r["teammate"]["driver"]["code"]) for r in data["races"]] == [
        ("aston_martin", "VER"),
        ("mercedes", "ANT"),
    ]
    assert {h["teammate"]["code"]: (h["race"], h["points"]) for h in data["head_to_head"]} == {
        "VER": ([1, 0], [12.0, 8.0]),
        "ANT": ([0, 1], [10.0, 25.0]),
    }


def test_a_season_the_driver_didnt_race(client, fake_jolpica):
    fake_season(fake_jolpica, [], lambda r: True, "2026/drivers/alonso")
    fake_jolpica["2026/driverStandings"] = driver_standings(2026, 0, [])
    r = client.get("/api/drivers/alonso/season/2026")
    assert r.status_code == 404


# --- teams ---------------------------------------------------------------------------------


def test_a_teams_history(client, fake_jolpica):
    fake_jolpica["constructors/mercedes"] = {
        "ConstructorTable": {"Constructors": [{**constructor("ANT"), "nationality": "German"}]}
    }
    for path, total in {"results/1": 130, "grid/1/results": 140, "drivers": 20}.items():
        fake_jolpica[f"constructors/mercedes/{path}"] = {"total": str(total)}
    fake_jolpica["constructors/mercedes/seasons"] = {"SeasonTable": {"Seasons": [{"season": "2025"}]}}

    data = client.get("/api/teams/mercedes/profile").json()
    assert data["team"] == {"id": "mercedes", "name": "Mercedes", "nationality": "German", "url": None}
    assert data["history"] == {"titles": [2014, 2015], "wins": 130, "poles": 140, "drivers": 20}
    assert data["seasons"] == [2025]


def test_a_teams_season(client, fake_jolpica):
    fake_season(fake_jolpica, MERCEDES, lambda r: True, "2026/constructors/mercedes")
    fake_jolpica["2026/constructorStandings"] = constructor_standings(2026, 3, [("ANT", 115, 2)])

    data = client.get("/api/teams/mercedes/season/2026").json()
    assert data["standing"] == {"position": "1", "points": 115.0, "wins": 2}
    assert [(d["driver"]["code"], d["points"]) for d in data["drivers"]] == [("ANT", 66.0), ("RUS", 49.0)]
    # Both cars, in race order, and the points they scored together
    r3 = data["races"][2]
    assert [c["driver"]["code"] for c in r3["cars"]] == ["RUS", "ANT"]
    assert r3["points"] == 25 + 18 + 8 + 6
    assert data["races"][1]["cars"][1]["finish"] == "R"


def test_unknown_team(client, fake_jolpica):
    fake_jolpica["constructors/nobody"] = {"ConstructorTable": {"Constructors": []}}
    assert client.get("/api/teams/nobody/profile").status_code == 404
