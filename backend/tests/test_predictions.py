from datetime import UTC, datetime

import pytest

from app.routers import predictions
from app.routers.predictions import score
from tests.conftest import sign_up
from tests.jolpica_data import driver_standings, qualifying, race, race_table, result

# --- scoring ---------------------------------------------------------------------------------

OUTCOME = {
    "p1": "antonelli", "p2": "max_verstappen", "p3": "russell", "pole": "max_verstappen", "fastest_lap": "norris",
}


def picks(p1, p2, p3, pole, fastest_lap):
    return {"p1": p1, "p2": p2, "p3": p3, "pole": pole, "fastest_lap": fastest_lap}


def test_perfect_prediction_scores_45():
    s = score(picks("antonelli", "max_verstappen", "russell", "max_verstappen", "norris"), OUTCOME)
    assert s["points"] == {"p1": 10, "p2": 10, "p3": 10, "bonus": 5, "pole": 5, "fastest_lap": 5}
    assert s["total"] == 45


def test_podium_drivers_in_the_wrong_places_score_5_each():
    s = score(picks("russell", "antonelli", "max_verstappen", "norris", "alonso"), OUTCOME)
    assert s["points"] == {"p1": 5, "p2": 5, "p3": 5, "bonus": 0, "pole": 0, "fastest_lap": 0}


def test_partly_right():
    s = score(picks("antonelli", "russell", "alonso", "antonelli", "norris"), OUTCOME)
    assert s["points"] == {"p1": 10, "p2": 5, "p3": 0, "bonus": 0, "pole": 0, "fastest_lap": 5}
    assert s["total"] == 20


def test_unknown_pole_or_fastest_lap_scores_nothing():
    s = score(picks("antonelli", "max_verstappen", "russell", "max_verstappen", "norris"),
              {**OUTCOME, "pole": None, "fastest_lap": None})
    assert s["total"] == 35


# --- the game through the API ------------------------------------------------------------------
# Round 1 (8 March): qualifying 10:00 UTC, race 13:00. Round 2 (15 March) not run yet.

SAI = picks("antonelli", "max_verstappen", "russell", "max_verstappen", "norris")  # 45
BEN = picks("max_verstappen", "antonelli", "norris", "antonelli", "max_verstappen")  # 5 + 5 = 10


@pytest.fixture
def season(database, fake_jolpica, monkeypatch):
    fake_jolpica["2026"] = race_table([
        race(2026, 1, "2026-03-08", "Australian Grand Prix"),
        race(2026, 2, "2026-03-15", "Chinese Grand Prix"),
    ])
    fake_jolpica["2026/driverStandings"] = driver_standings(2026, 1, [("ANT", 25, 1), ("VER", 18, 0)])
    fake_jolpica["2026/1/results"] = race_table([race(2026, 1, "2026-03-08", results=[
        result("ANT", "1", 58), result("VER", "2", 58), result("RUS", "3", 58),
        result("NOR", "4", 58, fastest_rank=1), result("ALO", "5", 58),
    ])])
    fake_jolpica["2026/1/qualifying"] = race_table([qualifying(2026, 1, "2026-03-08", ["VER", "ANT", "RUS"])])
    fake_jolpica["2026/2/results"] = race_table([])
    fake_jolpica["2026/last/results"] = fake_jolpica["2026/1/results"]  # the current grid
    fake_jolpica["2026/results"] = {"total": "5", **fake_jolpica["2026/1/results"]}
    fake_jolpica["2026/qualifying"] = {"total": "3", **fake_jolpica["2026/1/qualifying"]}

    def at(iso):
        monkeypatch.setattr(predictions, "_now", lambda: datetime.fromisoformat(iso).replace(tzinfo=UTC))

    at("2026-03-01T12:00:00")
    return at


def test_save_and_change_picks_before_qualifying(client, season):
    sai = sign_up(client)
    assert client.put("/api/predictions/2026/1", headers=sai, json=BEN).status_code == 200
    assert client.put("/api/predictions/2026/1", headers=sai, json=SAI).status_code == 200  # changed mind

    data = client.get("/api/predictions/2026/1", headers=sai).json()
    assert data["picks"] == SAI
    assert (data["locked"], data["lock_at"], data["count"]) == (False, "2026-03-08T10:00:00Z", 1)
    # Championship order first, then everyone else alphabetically
    assert [d["id"] for d in data["entrants"]] == ["antonelli", "max_verstappen", "alonso", "russell", "norris"]
    assert data["entrants"][0]["team"] == {"id": "mercedes", "name": "Mercedes"}
    assert data["entrants"][2]["team"] == {"id": "aston_martin", "name": "Aston Martin"}  # from the last race


def test_picks_must_be_valid(client, season):
    sai = sign_up(client)
    same = client.put("/api/predictions/2026/1", headers=sai, json={**SAI, "p2": "antonelli"})
    assert same.status_code == 400 and "three different" in same.json()["detail"]
    unknown = client.put("/api/predictions/2026/1", headers=sai, json={**SAI, "pole": "senna"})
    assert unknown.status_code == 400
    assert client.put("/api/predictions/2026/1", json=SAI).status_code == 401  # guest
    assert client.put("/api/predictions/2026/9", headers=sai, json=SAI).status_code == 404  # no such race


def test_picks_lock_when_qualifying_starts(client, season):
    sai = sign_up(client)
    season("2026-03-08T09:59:59")
    assert client.put("/api/predictions/2026/1", headers=sai, json=SAI).status_code == 200
    season("2026-03-08T10:00:00")
    locked = client.put("/api/predictions/2026/1", headers=sai, json=BEN)
    assert locked.status_code == 409
    assert client.get("/api/predictions/2026/1", headers=sai).json()["picks"] == SAI  # unchanged


def test_other_players_picks_stay_hidden_until_the_lock(client, season):
    sai = sign_up(client)
    ben = sign_up(client, name="Ben", email="ben@example.com")
    client.put("/api/predictions/2026/1", headers=sai, json=SAI)
    client.put("/api/predictions/2026/1", headers=ben, json=BEN)

    before = client.get("/api/predictions/2026/1", headers=sai).json()
    assert before["players"] is None and before["count"] == 2

    season("2026-03-08T11:00:00")  # qualifying under way: locked, no race result yet
    during = client.get("/api/predictions/2026/1", headers=sai).json()
    assert {p["name"] for p in during["players"]} == {"Sai", "Ben"}
    assert all(p["score"] is None for p in during["players"])


def test_scores_and_leaderboard_after_the_race(client, season):
    sai = sign_up(client)
    ben = sign_up(client, name="Ben", email="ben@example.com")
    sign_up(client, name="Cleo", email="cleo@example.com")  # never plays
    client.put("/api/predictions/2026/1", headers=sai, json=SAI)
    client.put("/api/predictions/2026/1", headers=ben, json=BEN)
    client.put("/api/predictions/2026/2", headers=ben, json=BEN)  # round 2 not raced yet

    season("2026-03-09T12:00:00")
    race1 = client.get("/api/predictions/2026/1", headers=ben).json()
    assert race1["outcome"] == OUTCOME
    assert race1["score"]["total"] == 10
    assert [(p["name"], p["score"]["total"], p["me"]) for p in race1["players"]] == [
        ("Sai", 45, False), ("Ben", 10, True),
    ]

    board = client.get("/api/predictions/2026/leaderboard", headers=ben).json()
    assert board["rounds"] == [{"round": 1, "name": "Australian Grand Prix"}]
    assert [(p["rank"], p["name"], p["total"], p["played"], p["me"]) for p in board["players"]] == [
        (1, "Sai", 45, 1, False), (2, "Ben", 10, 1, True),
    ]
    assert "email" not in board["players"][0]

    mine = client.get("/api/predictions/2026/mine", headers=ben).json()["predictions"]
    assert [(p["round"], p["score"]["total"] if p["score"] else None) for p in mine] == [(1, 10), (2, None)]


def test_next_race_to_predict(client, season, fake_jolpica):
    season("2026-03-10T12:00:00")
    assert client.get("/api/predictions/next").json() == {"season": 2026, "round": 2}

    season("2026-12-20T12:00:00")  # season over, next year's calendar not out yet
    fake_jolpica["2027"] = race_table([])
    assert client.get("/api/predictions/next").json() == {"season": 2026, "round": 2}
    fake_jolpica["2027"] = race_table([race(2027, 1, "2027-03-07")])
    assert client.get("/api/predictions/next").json() == {"season": 2027, "round": 1}
