import numpy as np
import pytest

from app.routers.telemetry import DELTA_STEP, MINI_SECTORS, _compare_traces, _deleted_times
from tests.jolpica_data import race, race_table, result


def test_deleted_times_read_from_race_control():
    messages = [
        {"message": "CAR 63 (RUS) TIME 1:21.695 DELETED - TRACK LIMITS AT TURN 4 LAP 7 14:21:05"},
        {"message": "CAR 4 (NOR) LAP DELETED"},  # no time: nothing to match
        {"message": "GREEN LIGHT - PIT EXIT OPEN"},
        {"message": None},
    ]
    assert _deleted_times(messages) == {("63", 81.695)}


def constant_speed_lap(length_m: float, lap_s: float, points: int = 501) -> dict:
    d = np.linspace(0, length_m, points)
    return {"d": d, "t": d / length_m * lap_s}


def test_compare_scales_both_laps_to_the_same_length():
    # Integrating speed gives slightly different lengths for the two laps (5000 m vs 5050 m)
    maths = _compare_traces(constant_speed_lap(5000, 100), constant_speed_lap(5050, 101))
    assert maths["length"] == pytest.approx(5025)
    assert maths["d_a"][-1] == pytest.approx(5025)
    assert maths["d_b"][-1] == pytest.approx(5025)
    assert np.allclose(np.diff(maths["grid"]), DELTA_STEP)


def test_delta_grows_steadily_when_b_is_slower_everywhere():
    maths = _compare_traces(constant_speed_lap(5000, 100), constant_speed_lap(5000, 101))
    delta = maths["delta"]
    assert delta[0] == pytest.approx(0)
    assert np.all(np.diff(delta) > 0)  # A pulls away all lap
    assert delta[-1] == pytest.approx(1, abs=0.01)  # about the 1 s lap time difference
    assert len(maths["mini_sectors"]) == MINI_SECTORS
    assert {s["faster"] for s in maths["mini_sectors"]} == {"a"}
    assert maths["mini_sectors"][0]["gain"] == pytest.approx(1 / MINI_SECTORS, abs=0.001)
    assert maths["mini_sectors"][0]["start"] == 0
    assert maths["mini_sectors"][-1]["end"] == 5000


def test_mini_sectors_split_when_each_driver_is_faster_somewhere():
    # B loses 1 s in the first half of the lap and gains 1 s back in the second
    d = np.linspace(0, 5000, 501)
    a = {"d": d, "t": d / 50}  # 100 s
    b_t = np.where(d <= 2500, d / 2500 * 51, 51 + (d - 2500) / 2500 * 49)
    maths = _compare_traces(a, {"d": d, "t": b_t})

    assert maths["delta"][-1] == pytest.approx(0, abs=0.01)
    assert max(maths["delta"]) == pytest.approx(1, abs=0.01)
    first, second = maths["mini_sectors"][:12], maths["mini_sectors"][13:]
    assert {s["faster"] for s in first} == {"a"}
    assert {s["faster"] for s in second} == {"b"}


def test_session_laps_skip_deleted_laps(client, fake_jolpica, fake_openf1):
    fake_jolpica["2026/23/results"] = race_table([
        race(2026, 23, "2026-12-06", "Abu Dhabi Grand Prix", [
            result("VER", "1", 58, time="1:27:36.635"),
            result("RUS", "2", 58, time="+1.000"),
        ])
    ])
    fake_openf1["sessions"] = [
        {"session_name": "Race", "date_start": "2026-12-06T13:00:00+00:00", "session_key": 2, "meeting_key": 1},
        {"session_name": "Qualifying", "date_start": "2026-12-05T14:00:00+00:00", "session_key": 1, "meeting_key": 1},
    ]
    fake_openf1["laps"] = [
        {"driver_number": 63, "lap_number": 7, "date_start": "2026-12-05T14:10:00", "lap_duration": 81.695},
        {"driver_number": 63, "lap_number": 9, "date_start": "2026-12-05T14:14:00", "lap_duration": 81.9},
        {"driver_number": 3, "lap_number": 8, "date_start": "2026-12-05T14:12:00", "lap_duration": 81.8},
        {"driver_number": 3, "lap_number": 1, "date_start": None, "lap_duration": 80.0},  # no start time: unusable
    ]
    fake_openf1["race_control"] = [{"message": "CAR 63 (RUS) TIME 1:21.695 DELETED - TRACK LIMITS AT TURN 4"}]

    data = client.get("/api/telemetry/2026/23?session=qualifying").json()

    assert data["available"] == ["qualifying", "race"]
    assert [(d["code"], d["lap_number"], d["lap_time"]) for d in data["drivers"]] == [
        ("VER", 8, 81.8),
        ("RUS", 9, 81.9),  # lap 7 was quicker but deleted
    ]
