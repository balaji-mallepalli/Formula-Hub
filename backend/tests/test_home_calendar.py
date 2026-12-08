"""/api/home and /api/calendar/{year}, with the clock frozen at different points of the year."""

from datetime import datetime, timezone

import pytest

from app.routers import calendar, home
from tests.jolpica_data import (
    constructor_standings,
    driver_standings,
    race,
    race_table,
    result,
)


@pytest.fixture
def freeze(monkeypatch):
    def set_now(iso: str):
        now = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc)

        class Frozen(datetime):
            @classmethod
            def now(cls, tz=None):
                return now

        monkeypatch.setattr(home, "datetime", Frozen)
        monkeypatch.setattr(calendar, "datetime", Frozen)

    return set_now


SEASON_2026 = [
    race(2026, 1, "2026-03-08", "Australian Grand Prix"),
    race(2026, 2, "2026-12-06", "Abu Dhabi Grand Prix"),
]
LAST_RACE = race_table([
    race(2026, 2, "2026-12-06", "Abu Dhabi Grand Prix", [
        result("VER", "1", 58, time="1:27:36.635", points=25),
        result("NOR", "2", 58, time="+1.672", points=18, fastest_rank=1, fastest="1:27.335"),
        result("ANT", "3", 58, time="+2.315", points=15),
        result("RUS", "4", 58, time="+5.533", points=12),
    ])
])


def season_2026(fake_jolpica, standings_round: int):
    fake_jolpica["2026"] = race_table(SEASON_2026)
    fake_jolpica["2026/driverStandings"] = driver_standings(2026, standings_round, [
        ("ANT", 442, 10), ("VER", 341, 5), ("RUS", 294, 3), ("NOR", 284, 3), ("ALO", 20, 0),
    ])
    fake_jolpica["2026/constructorStandings"] = constructor_standings(2026, standings_round, [
        ("ANT", 736, 13), ("NOR", 500, 3), ("VER", 485, 5), ("ALO", 30, 0),
    ])
    fake_jolpica["2026/last/results"] = LAST_RACE


def test_home_mid_season_shows_the_next_race(client, fake_jolpica, freeze):
    freeze("2026-06-10T12:00:00")
    season_2026(fake_jolpica, standings_round=1)
    fake_jolpica["current"] = race_table(SEASON_2026)

    data = client.get("/api/home").json()

    assert data["next_race"]["round"] == 2
    assert data["next_race"]["next_session"] == {"name": "Qualifying", "start": "2026-12-06T10:00:00Z"}
    assert data["season"]["year"] == 2026
    assert (data["season"]["round"], data["season"]["rounds"], data["season"]["complete"]) == (1, 2, False)
    assert data["next_season"] is None


def test_home_off_season_shows_the_final_result_and_next_season(client, fake_jolpica, freeze):
    freeze("2026-12-08T12:00:00")
    season_2026(fake_jolpica, standings_round=2)
    fake_jolpica["current"] = race_table(SEASON_2026)  # every session is in the past
    fake_jolpica["2027"] = race_table([race(2027, 1, "2027-03-07", "Australian Grand Prix")])

    data = client.get("/api/home").json()

    assert data["next_race"] is None
    season = data["season"]
    assert season["complete"] is True
    assert [d["driver"]["code"] for d in season["drivers"]] == ["ANT", "VER", "RUS", "NOR", "ALO"]
    assert len(season["constructors"]) == 3  # top 3 only
    last = season["last_race"]
    assert last["name"] == "Abu Dhabi Grand Prix"
    assert [r["driver"]["code"] for r in last["podium"]] == ["VER", "NOR", "ANT"]
    assert last["fastest_lap"] == {"driver": last["podium"][1]["driver"], "time": "1:27.335"}
    assert data["next_season"] == {
        "year": 2027,
        "name": "Australian Grand Prix",
        "locality": "Testville",
        "country": "Testland",
        "start": "2027-03-07T13:00:00Z",
    }


def test_home_off_season_before_next_calendar_is_out(client, fake_jolpica, freeze):
    freeze("2026-12-08T12:00:00")
    season_2026(fake_jolpica, standings_round=2)
    fake_jolpica["current"] = race_table(SEASON_2026)
    fake_jolpica["2027"] = race_table([])

    data = client.get("/api/home").json()

    assert data["season"]["complete"] is True
    assert data["next_season"] is None


def test_home_in_january_falls_back_to_last_season(client, fake_jolpica, freeze):
    freeze("2027-01-15T12:00:00")
    season_2026(fake_jolpica, standings_round=2)
    fake_jolpica["2027/driverStandings"] = driver_standings(2027, 0, [])  # no race run yet
    fake_jolpica["current"] = race_table([race(2027, 1, "2027-03-07", "Australian Grand Prix")])

    data = client.get("/api/home").json()

    assert data["season"]["year"] == 2026
    assert data["season"]["drivers"][0]["driver"]["code"] == "ANT"
    assert data["next_race"]["season"] == 2027


def test_calendar_adds_each_races_winner(client, fake_jolpica):
    fake_jolpica["2026"] = race_table(SEASON_2026 + [race(2026, 3, "2026-12-13", "Extra Grand Prix")])
    fake_jolpica["2026/results/1"] = race_table([
        race(2026, 1, "2026-03-08", results=[result("RUS", "1", 58)]),
        race(2026, 2, "2026-12-06", results=[result("VER", "1", 58)]),
    ])

    races = client.get("/api/calendar/2026").json()

    assert [r["round"] for r in races] == [1, 2, 3]
    assert races[0]["winner"]["driver"]["name"] == "George Russell"
    assert races[1]["winner"]["team"] == {"id": "red_bull", "name": "Red Bull"}
    assert races[2]["winner"] is None  # not raced yet
    # Sessions in time order, the race last
    assert [s["name"] for s in races[0]["sessions"]] == ["Qualifying", "Race"]
