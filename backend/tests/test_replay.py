from datetime import datetime, timedelta, timezone

from app.routers.replay import _build_frames, _line_crossings, _race_events, _timelines, _tyre_on_lap

START = datetime(2026, 12, 6, 13, 0, tzinfo=timezone.utc)


def at(seconds: float) -> str:
    """ISO time `seconds` after the start, as OpenF1 writes it."""
    return (START + timedelta(seconds=seconds)).isoformat()


def lap(car: int, n: int, start: float, duration: float | None = None) -> dict:
    return {"driver_number": car, "lap_number": n, "date_start": at(start), "lap_duration": duration}


T0 = START.timestamp()


# --- line crossings and timelines ---------------------------------------------------------


def test_line_crossing_is_the_next_laps_start_or_start_plus_duration():
    laps = [
        lap(1, 1, 0, 90),  # lap 2 starts at 91, which is when lap 1 really ended
        lap(1, 2, 91, 89),  # last racing lap: start + duration
        lap(1, 3, 180, 120),  # slow-down lap after the flag: ignored
    ]
    crossings = _line_crossings(laps, total_laps=2)
    assert crossings["1"] == {1: T0 + 91, 2: T0 + 180}


def test_timelines_fill_a_missing_lap_halfway():
    laps = [lap(1, 1, 0)]
    crossings = {"1": {2: T0 + 200}}  # no crossing recorded for lap 1
    race_start, timelines = _timelines(laps, crossings)
    assert race_start == T0
    assert timelines["1"] == [0, 100, 200]


# --- race control, tyres -----------------------------------------------------------------


def test_race_events_keep_safety_car_and_red_flags_only():
    messages = [
        {"lap_number": 5, "category": "SafetyCar", "message": "SAFETY CAR DEPLOYED"},
        {"lap_number": 5, "category": "SafetyCar", "message": "SAFETY CAR DEPLOYED"},  # repeated
        {"lap_number": 6, "category": "Flag", "flag": "YELLOW", "message": "YELLOW IN TRACK SECTOR 4"},
        {"lap_number": 9, "category": "Flag", "flag": "RED", "message": "RED FLAG"},
        {"lap_number": None, "category": "SafetyCar", "message": "before the start"},
    ]
    assert _race_events(messages) == {5: ["SAFETY CAR DEPLOYED"], 9: ["RED FLAG"]}


def test_tyre_on_lap_gives_compound_and_age():
    stints = [
        {"lap_start": 1, "lap_end": 20, "compound": "soft", "tyre_age_at_start": 2},
        {"lap_start": 21, "lap_end": None, "compound": "HARD", "tyre_age_at_start": 0},  # still running
    ]
    assert _tyre_on_lap(stints, 5) == ("SOFT", 6)
    assert _tyre_on_lap(stints, 30) == ("HARD", 9)
    assert _tyre_on_lap([], 5) == (None, None)


# --- frames ------------------------------------------------------------------------------
# A 3-lap toy race:
#   car 1: leads lap 1, passed on lap 2, wins
#   car 2: leads lap 2, pits on lap 2, second
#   car 3: slow; lapped on lap 2, classified a lap down
#   car 4: retires after lap 1


def toy_frames():
    crossings = {
        "1": {1: 100, 2: 200, 3: 300},
        "2": {1: 101, 2: 199.5, 3: 302},
        "3": {1: 150, 2: 310},  # finishes lap 2 after the leader finished lap 3
        "4": {1: 120},
    }
    drivers = {car: {"number": car} for car in ("1", "2", "3", "4")}
    return _build_frames(
        drivers=drivers,
        classified={"1", "2", "3"},
        crossings=crossings,
        stints_by_car={"1": [{"lap_start": 1, "lap_end": None, "compound": "MEDIUM", "tyre_age_at_start": 0}]},
        pit_laps={"2": {2}},
        events={2: ["SAFETY CAR DEPLOYED"]},
        race_start=0,
        total_laps=3,
    )


def rows(frame):
    return {r["number"]: r for r in frame["order"]}


def test_frames_order_follows_line_crossings():
    frames = toy_frames()
    assert [f["lap"] for f in frames] == [1, 2, 3]
    assert [r["number"] for r in frames[0]["order"]] == ["1", "2", "4", "3"]
    assert [r["number"] for r in frames[1]["order"]] == ["2", "1", "3", "4"]  # car 2 passed car 1
    assert [r["number"] for r in frames[2]["order"]] == ["1", "2", "3", "4"]


def test_frames_gap_and_interval_on_the_lead_lap():
    lap1 = rows(toy_frames()[0])
    assert lap1["1"]["gap"] is None and lap1["1"]["interval"] is None  # the leader
    assert (lap1["2"]["gap"], lap1["2"]["interval"]) == (1, 1)
    assert (lap1["4"]["gap"], lap1["4"]["interval"]) == (20, 19)
    assert (lap1["3"]["gap"], lap1["3"]["interval"]) == (50, 30)


def test_frames_lapped_car_shows_laps_down_not_a_gap():
    frames = toy_frames()
    lap2 = rows(frames[1])
    assert lap2["3"]["laps_down"] == 1
    assert lap2["3"]["gap"] is None and lap2["3"]["interval"] is None
    # On the last lap it never crosses the line again, but it's classified: still running, a lap down
    lap3 = rows(frames[2])
    assert "out" not in lap3["3"]
    assert lap3["3"]["laps_down"] == 1


def test_frames_retired_car_drops_to_the_bottom():
    frames = toy_frames()
    assert "out" not in rows(frames[0])["4"]
    assert frames[1]["order"][-1] == {"number": "4", "out": True}
    assert frames[2]["order"][-1] == {"number": "4", "out": True}


def test_frames_pit_stops_tyres_events_and_time():
    frames = toy_frames()
    assert rows(frames[1])["2"]["pit"] is True
    assert rows(frames[2])["2"]["pit"] is False
    assert (rows(frames[2])["1"]["compound"], rows(frames[2])["1"]["tyre_age"]) == ("MEDIUM", 2)
    assert rows(frames[0])["2"]["compound"] is None  # no stint data for this car
    assert frames[1]["events"] == ["SAFETY CAR DEPLOYED"] and frames[0]["events"] == []
    # Seconds since the start when the leader finished each lap (drives the track map)
    assert [f["time"] for f in frames] == [100, 199.5, 300]
