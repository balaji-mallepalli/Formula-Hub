"""The race events timeline: race control in plain English, pit stops and retirements.
Messages are copied from real OpenF1 data (Abu Dhabi 2026)."""

import pytest

from app import race_events
from app.race_events import build, cars_in, plain
from tests.jolpica_data import race, race_table, result


def rc(lap, message, category="Other", flag=None, driver=None, date="2026-12-06T13:10:00+00:00"):
    return {"lap_number": lap, "message": message, "category": category, "flag": flag, "driver_number": driver,
            "date": date}


# --- plain English --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("message", "text"),
    [
        (
            "FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 10 (GAS) - CAUSING A COLLISION (17:04:14)",
            "5-second time penalty for GAS - causing a collision",
        ),
        (
            "TURN 6 INCIDENT INVOLVING CARS 41 (LIN) AND 10 (GAS) NOTED (17:04:14)",
            "Turn 6 incident involving LIN and GAS noted",
        ),
        (
            "CAR 30 (LAW) TIME 1:31.134 DELETED - TRACK LIMITS AT TURN 1 LAP 5 17:10:13",
            "LAW: lap 5 time deleted, track limits at turn 1",
        ),
        (
            "CAR 1 (NOR) LAP DELETED - TRACK LIMITS AT TURN 7 LAP 31 17:49:40 (PIT)",
            "NOR: lap 31 deleted, track limits at turn 7",
        ),
        ("VSC DEPLOYED", "VSC deployed"),
        (
            "INCIDENT INVOLVING CAR 51 (CAM) NOTED - FAILING TO FOLLOW RACE DIRECTORS INSTRUCTIONS – PRACTICE",
            "Incident involving CAM noted - failing to follow race directors instructions – practice",
        ),
    ],
)
def test_plain_reads_like_a_sentence(message, text):
    assert plain(message) == text


def test_cars_in_finds_every_car_named():
    assert cars_in("TURN 6 INCIDENT INVOLVING CARS 41 (LIN) AND 10 (GAS) NOTED") == [41, 10]
    assert cars_in("VSC DEPLOYED") == []


# --- grouping -----------------------------------------------------------------------------------


def test_each_message_lands_in_its_group_and_noise_is_dropped():
    messages = [
        rc(1, "SESSION STARTED", category="SessionStatus"),
        rc(2, "VSC DEPLOYED", category="SafetyCar"),
        rc(2, "VSC ENDING", category="SafetyCar"),
        rc(9, "SAFETY CAR DEPLOYED", category="SafetyCar"),
        rc(11, "SAFETY CAR IN THIS LAP", category="SafetyCar"),
        rc(20, "RED FLAG", category="Flag", flag="RED"),
        rc(7, "FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 10 (GAS) - CAUSING A COLLISION (17:04:14)"),
        rc(21, "FIA STEWARDS: PENALTY SERVED - 5 SECOND TIME PENALTY FOR CAR 10 (GAS) (17:04:14)"),
        rc(6, "FIA STEWARDS: TURN 6 INCIDENT INVOLVING CARS 41 (LIN) AND 10 (GAS) - UNDER INVESTIGATION"),
        rc(7, "FIA STEWARDS: TURN 7 INCIDENT INVOLVING CARS 81 (PIA) AND 44 (HAM) REVIEWED NO FURTHER INVESTIGATION"),
        rc(58, "FIA STEWARDS: TURN 6 INCIDENT INVOLVING CAR 1 (NOR) WILL BE INVESTIGATED AFTER THE RACE"),
        rc(18, "BLACK AND WHITE FLAG FOR CAR 18 (STR) - TRACK LIMITS", category="Flag", flag="BLACK AND WHITE",
           driver=18),
        rc(9, "CAR 3 (VER) TIME 1:29.220 DELETED - TRACK LIMITS AT TURN 1 LAP 3 17:06:58"),
        rc(58, "CHEQUERED FLAG", category="Flag", flag="CHEQUERED"),
        # Noise
        rc(10, "WAVED BLUE FLAG FOR CAR 77 (BOT) TIMED AT 16:22:15", category="Flag", flag="BLUE", driver=77),
        rc(1, "YELLOW IN TRACK SECTOR 15", category="Flag", flag="YELLOW"),
        rc(1, "RISK OF RAIN FOR THE F1 RACE IS 0%"),
        rc(1, "OVERTAKE ENABLED"),
        rc(None, "SAFETY CAR DEPLOYED", category="SafetyCar"),  # no lap: before the start
    ]
    kinds = [(e["lap"], e["group"], e["kind"]) for e in build(messages, [], [])]
    assert sorted(kinds) == sorted([
        (1, "race", "start"),
        (2, "race", "vsc"),
        (2, "race", "vsc_end"),
        (9, "race", "sc"),
        (11, "race", "sc_end"),
        (20, "race", "red_flag"),
        (7, "stewards", "penalty"),
        (21, "stewards", "penalty_served"),
        (6, "stewards", "investigation"),
        (7, "stewards", "no_action"),
        (58, "stewards", "after_race"),
        (18, "warning", "black_and_white"),
        (9, "track_limits", "deleted"),
        (58, "race", "chequered"),
    ])


def test_events_are_in_lap_order_with_the_cars_named():
    messages = [
        rc(7, "FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 10 (GAS) - CAUSING A COLLISION",
           date="2026-12-06T13:20:00+00:00"),
        rc(2, "VSC DEPLOYED", category="SafetyCar", date="2026-12-06T13:05:00+00:00"),
    ]
    events = build(messages, [], [])
    assert [e["lap"] for e in events] == [2, 7]
    assert events[1]["cars"] == [10]


# --- pit stops and retirements ------------------------------------------------------------------


def test_pit_stops_give_the_stationary_time_or_else_the_pit_lane_time():
    pits = [
        {"lap_number": 14, "driver_number": 3, "stop_duration": 2.5, "pit_duration": 21.464, "date": "x"},
        {"lap_number": 20, "driver_number": 1, "pit_duration": 23.06, "date": "y"},  # older seasons
    ]
    assert [(e["lap"], e["text"], e["cars"]) for e in build([], pits, [])] == [
        (14, "Pit stop: 2.5 s stationary", [3]),
        (20, "Pit stop: 23.1 s in the pit lane", [1]),
    ]


def test_retirements_land_on_the_lap_the_car_stopped():
    results = [
        {"number": "3", "position": "1", "status": "Finished", "laps": 58},
        {"number": "77", "position": "R", "status": "Engine", "laps": 23},
        {"number": "41", "position": "R", "status": "Retired", "laps": 0},
        {"number": "14", "position": "W", "status": "Withdrew", "laps": 0},
        {"number": "18", "position": "D", "status": "Disqualified", "laps": 58},
    ]
    events = {e["cars"][0]: e for e in build([], [], results)}
    assert (events[77]["lap"], events[77]["text"]) == (24, "Retired on lap 24 (engine)")
    assert (events[41]["lap"], events[41]["text"]) == (1, "Retired on lap 1")
    assert (events[14]["kind"], events[14]["text"]) == ("did_not_start", "Did not start")
    assert (events[18]["group"], events[18]["lap"]) == ("stewards", 58)
    assert 3 not in events


# --- the endpoint -------------------------------------------------------------------------------


def test_endpoint_returns_the_timeline(client, fake_jolpica, fake_openf1):
    fake_jolpica["2026/24/results"] = race_table([
        race(2026, 24, "2026-12-06", "Abu Dhabi Grand Prix", results=[
            result("VER", "1", 58, time="1:27:36.635"),
            result("NOR", "R", 30, status="Gearbox"),
        ])
    ])
    fake_openf1["sessions"] = [{"session_key": 11436, "date_start": "2026-12-06T13:00:00+00:00"}]
    fake_openf1["race_control"] = [rc(38, "VSC DEPLOYED", category="SafetyCar")]
    fake_openf1["pit"] = [{"lap_number": 14, "driver_number": 3, "stop_duration": 2.5}]

    r = client.get("/api/events/2026/24")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == "Abu Dhabi Grand Prix" and body["total_laps"] == 58
    assert body["drivers"]["3"]["code"] == "VER"
    assert [(e["lap"], e["kind"]) for e in body["events"]] == [(14, "pit"), (31, "retired"), (38, "vsc")]


def test_races_before_openf1_get_a_clear_message(client, fake_jolpica, fake_openf1):
    fake_jolpica["2019/1/results"] = race_table([race(2019, 1, "2019-03-17", results=[result("VER", "1", 58)])])
    r = client.get("/api/events/2019/1")
    assert r.status_code == 404
    assert "2023" in r.json()["detail"]


def test_bad_paths_are_refused(client):
    assert client.get("/api/events/20x6/1").status_code == 422


def test_replay_marks_only_key_groups():
    assert set(race_events.KEY_GROUPS) == {"race", "stewards", "warning", "retirement"}
