from app.routers.results import _gap
from tests.jolpica_data import race, race_table, result


def test_gap_winner_shows_race_time():
    r = {"laps": "58", "status": "Finished", "Time": {"time": "1:27:36.635"}}
    assert _gap(r, 58) == "1:27:36.635"


def test_gap_lead_lap_finisher_shows_seconds_behind():
    r = {"laps": "58", "status": "Finished", "Time": {"time": "+5.123"}}
    assert _gap(r, 58) == "+5.123"


def test_gap_lapped_cars_count_laps_not_time():
    # Jolpica's time for a lapped car isn't a gap to the winner, so it's ignored
    assert _gap({"laps": "57", "status": "Lapped", "Time": {"time": "+1:02.3"}}, 58) == "+1 Lap"
    assert _gap({"laps": "56", "status": "+2 Laps"}, 58) == "+2 Laps"


def test_gap_retired_car_has_none():
    assert _gap({"laps": "30", "status": "Engine"}, 58) is None


def test_results_endpoint(client, fake_jolpica):
    fake_jolpica["2026/23/results"] = race_table([
        race(2026, 23, "2026-12-06", "Abu Dhabi Grand Prix", [
            result("VER", "1", 58, time="1:27:36.635", grid=4, points=25),
            result("ANT", "2", 58, time="+2.315", grid=2, points=18, fastest_rank=1, fastest="1:27.335"),
            result("ALO", "3", 57, status="Lapped", grid=10, points=15),
            result("NOR", "R", 12, status="Accident", grid=7),
        ])
    ])

    data = client.get("/api/results/2026/23").json()

    assert (data["season"], data["round"], data["name"]) == (2026, 23, "Abu Dhabi Grand Prix")
    rows = data["results"]
    assert [r["driver"]["code"] for r in rows] == ["VER", "ANT", "ALO", "NOR"]
    assert [r["time"] for r in rows] == ["1:27:36.635", "+2.315", "+1 Lap", None]
    assert rows[1]["fastest_lap"] == "1:27.335" and rows[1]["fastest_lap_rank"] == 1
    assert rows[3]["position"] == "R" and rows[3]["status"] == "Accident"
    assert rows[0]["team"] == {"id": "red_bull", "name": "Red Bull"}


def test_results_not_raced_yet_is_404(client, fake_jolpica):
    fake_jolpica["2026/24/results"] = race_table([])
    assert client.get("/api/results/2026/24").status_code == 404
