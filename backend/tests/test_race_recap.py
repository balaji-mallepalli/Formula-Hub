"""AI race recaps: the fact sheet the model gets, and writing each recap only once."""

import pytest

from app import config, db, race_recap, writer
from app.routers import recap
from tests.jolpica_data import driver_standings, race, race_table, result


def row(code, name, team, position, grid, laps=58, status="Finished", time=None, rank=None, number="1"):
    return {
        "position": position, "number": number, "grid": grid, "laps": laps, "status": status, "time": time,
        "points": 0, "fastest_lap": "1:27.335" if rank == 1 else None, "fastest_lap_rank": rank,
        "driver": {"id": code.lower(), "code": code, "name": name}, "team": {"id": team.lower(), "name": team},
    }


RESULT = {
    "season": 2026, "round": 23, "name": "Abu Dhabi Grand Prix", "circuit": "Yas Marina Circuit",
    "date": "2026-12-06",
    "results": [
        row("VER", "Max Verstappen", "Red Bull", "1", 4, time="1:27:36.635", rank=1, number="3"),
        row("PIA", "Oscar Piastri", "McLaren", "2", 5, time="+1.672", number="81"),
        row("HAD", "Isack Hadjar", "Red Bull", "3", 1, time="+23.772", number="6"),
        row("GAS", "Pierre Gasly", "Alpine", "4", 11, time="+1:14.443", number="10"),
        row("BOT", "Valtteri Bottas", "Cadillac", "R", 18, laps=23, status="Engine", number="77"),
    ],
}
EVENTS = [
    {"lap": 7, "group": "stewards", "kind": "penalty", "text": "5-second time penalty for GAS - causing a collision",
     "cars": [10]},
    {"lap": 14, "group": "pit", "kind": "pit", "text": "Pit stop", "cars": [3]},
    {"lap": 24, "group": "retirement", "kind": "retired", "text": "Retired on lap 24 (engine)", "cars": [77]},
    {"lap": 38, "group": "race", "kind": "vsc", "text": "VSC deployed", "cars": []},
]
STANDINGS = [
    {"position": "1", "points": 442.0, "driver": {"name": "Andrea Kimi Antonelli"}},
    {"position": "2", "points": 341.0, "driver": {"name": "Max Verstappen"}},
]


# --- the fact sheet -------------------------------------------------------------------------


def test_fact_sheet_has_the_race_in_numbers():
    sheet = race_recap.facts(RESULT, EVENTS, STANDINGS, rounds=24)
    assert "round 23 of 24" in sheet and "last race" not in sheet
    assert "P1 Max Verstappen (Red Bull), started P4, 1:27:36.635" in sheet
    assert "Pole position: Isack Hadjar, finished P3." in sheet
    assert "Pierre Gasly from P11 to P4 (+7)" in sheet
    assert "Fastest lap: Max Verstappen, 1:27.335." in sheet
    assert "Valtteri Bottas: retired on lap 24 (engine)" in sheet
    assert "lap 38: VSC deployed" in sheet
    # Driver codes from race control become names for the model
    assert "lap 7: 5-second time penalty for Pierre Gasly - causing a collision" in sheet
    assert "Max Verstappen 1, Oscar Piastri 0" in sheet
    assert "Andrea Kimi Antonelli leads on 442 points, 101 ahead of Max Verstappen (341)." in sheet


def test_last_race_names_the_champion():
    sheet = race_recap.facts(RESULT, EVENTS, STANDINGS, rounds=23)
    assert "This was the last race of the season." in sheet
    assert "Andrea Kimi Antonelli is the 2026 world champion with 442 points" in sheet


def test_before_2023_the_sheet_uses_results_only():
    sheet = race_recap.facts(RESULT, [], [])
    assert "Valtteri Bottas: did not finish (engine, 23 laps done)" in sheet
    assert "Safety Car" not in sheet and "Stewards" not in sheet and "championship" not in sheet


# --- the endpoint ---------------------------------------------------------------------------


@pytest.fixture
def abu_dhabi(fake_jolpica, fake_openf1, monkeypatch):
    fake_jolpica["2026/23/results"] = race_table([race(2026, 23, "2026-12-06", "Abu Dhabi Grand Prix", results=[
        result("VER", "1", 58, time="1:27:36.635", grid=4, points=25, fastest_rank=1),
        result("NOR", "2", 58, time="+1.672", grid=1, points=18),
    ])])
    fake_jolpica["2026/23/driverStandings"] = driver_standings(2026, 23, [("ANT", 442, 10), ("VER", 341, 6)])
    fake_openf1["sessions"] = [{"session_key": 11436, "date_start": "2026-12-06T13:00:00+00:00"}]
    fake_openf1["race_control"] = [{"lap_number": 38, "message": "VSC DEPLOYED", "category": "SafetyCar",
                                    "date": "2026-12-06T14:00:00+00:00"}]

    async def rounds(year):
        return 23

    monkeypatch.setattr(recap, "_rounds", rounds)
    written = []

    def generate(system, sheet):
        written.append(sheet)
        return "Verstappen won the Abu Dhabi Grand Prix.", "gemini-test"

    monkeypatch.setattr(writer, "generate", generate)
    return written


def test_recap_is_written_once_then_reused(client, abu_dhabi):
    first = client.get("/api/recap/2026/23")
    assert first.status_code == 200, first.text
    assert first.json()["text"] == "Verstappen won the Abu Dhabi Grand Prix."
    assert "lap 38: VSC deployed" in abu_dhabi[0]
    assert "is the 2026 world champion" in abu_dhabi[0]

    second = client.get("/api/recap/2026/23")
    assert second.json() == first.json()
    assert len(abu_dhabi) == 1  # no second AI call


def test_daily_limit_stops_new_recaps(client, abu_dhabi, monkeypatch):
    monkeypatch.setattr(config, "RECAP_DAILY_LIMIT", 0)
    r = client.get("/api/recap/2026/23")
    assert r.status_code == 429
    assert abu_dhabi == []


def test_no_writer_gives_503(client, abu_dhabi, monkeypatch):
    def unavailable(system, sheet):
        raise writer.WriterUnavailable("The AI writer is busy right now. Try again in a few minutes.")

    monkeypatch.setattr(writer, "generate", unavailable)
    r = client.get("/api/recap/2026/23")
    assert (r.status_code, r.json()["detail"]) == (503, "The AI writer is busy right now. Try again in a few minutes.")
    assert recap._today["count"] == 0  # a failed attempt doesn't use up the daily limit


def test_race_without_results_gives_404(client, fake_jolpica):
    fake_jolpica["2026/24/results"] = race_table([])
    assert client.get("/api/recap/2026/24").status_code == 404


def test_recap_is_saved_in_postgres(client, abu_dhabi, database, monkeypatch):
    db.execute("DELETE FROM race_recaps")
    monkeypatch.setattr(recap, "STORE_ENABLED", True)
    client.get("/api/recap/2026/23")
    saved = db.fetch_one("SELECT model, text FROM race_recaps WHERE season = 2026 AND round = 23")
    assert saved == {"model": "gemini-test", "text": "Verstappen won the Abu Dhabi Grand Prix."}

    monkeypatch.setattr(recap, "_memory", {})  # e.g. after a restart
    assert client.get("/api/recap/2026/23").status_code == 200
    assert len(abu_dhabi) == 1
