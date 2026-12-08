"""Driver head-to-head: compare two drivers' fastest laps of a session.

GET /api/telemetry/{year}/{round}?session=qualifying
    -> each driver's fastest valid lap of that session (to pick from)
GET /api/telemetry/{year}/{round}/compare?session=qualifying&a=63&b=12
    -> both laps' speed / throttle / brake / gear traces, the time delta
       between them and a track map coloured by who was faster where

All from OpenF1 (car_data is sampled ~3.7 times a second):
  - distance isn't in the data, so we integrate speed over time
  - the two laps come out a few metres different in length, so both are
    scaled to the same length; that lines the corners up
  - delta at distance d = time B needed to reach d - time A needed
"""

import asyncio
import re
from datetime import datetime, timedelta

import numpy as np
from fastapi import APIRouter, HTTPException, Path, Query

from app import openf1
from app.routers.results import race_results
from app.routers.strategy import _find_race_session

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])

# Our session ids -> OpenF1 session names (the sprint qualifying was called
# "Sprint Shootout" in 2023)
SESSIONS = {
    "qualifying": ["Qualifying"],
    "race": ["Race"],
    "sprint": ["Sprint"],
    "sprint_qualifying": ["Sprint Qualifying", "Sprint Shootout"],
}
SESSION_PARAM = Query("qualifying", pattern="^(" + "|".join(SESSIONS) + ")$")
DELTA_STEP = 10  # metres between delta points
MINI_SECTORS = 25


def _ts(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


async def _weekend(year: str, rnd: str, session: str):
    """Jolpica results (names, teams) + the OpenF1 session of that weekend."""
    result = await race_results(year=year, round=rnd)
    race = await _find_race_session(int(year), result["date"])
    sessions = await openf1.get("sessions", meeting_key=race["meeting_key"])
    found = next((s for s in sessions if s["session_name"] in SESSIONS[session]), None)
    if not found:
        raise HTTPException(404, f"No {session.replace('_', ' ')} session at this race weekend.")
    drivers = {
        r["number"]: {"number": r["number"], **r["driver"], "team": r["team"]}
        for r in result["results"]
    }
    available = [k for k, names in SESSIONS.items() if any(s["session_name"] in names for s in sessions)]
    return result, found, drivers, available


def _deleted_times(messages: list[dict]) -> set[tuple[str, float]]:
    """(car, lap time) of laps the stewards deleted, e.g. for track limits.

    The message looks like "CAR 63 (RUS) TIME 1:21.695 DELETED - TRACK LIMITS ..."
    """
    deleted = set()
    for m in messages:
        hit = re.search(r"CAR (\d+).*?TIME (\d+):(\d+\.\d+) DELETED", m.get("message") or "")
        if hit:
            car, minutes, seconds = hit.groups()
            deleted.add((car, round(int(minutes) * 60 + float(seconds), 3)))
    return deleted


async def _fastest_laps(session_key: int) -> dict[str, dict]:
    """Car number -> that car's fastest lap which wasn't deleted."""
    laps = await openf1.get("laps", session_key=session_key)
    deleted = _deleted_times(await openf1.get("race_control", session_key=session_key))
    best = {}
    for lap in laps:
        car, duration = str(lap["driver_number"]), lap.get("lap_duration")
        if not duration or not lap.get("date_start") or (car, round(duration, 3)) in deleted:
            continue
        if car not in best or duration < best[car]["lap_duration"]:
            best[car] = lap
    return best


@router.get("/{year}/{rnd}")
async def session_laps(
    year: str = Path(pattern=r"^\d{4}$"),
    rnd: str = Path(pattern=r"^\d{1,2}$"),
    session: str = SESSION_PARAM,
):
    result, found, drivers, available = await _weekend(year, rnd, session)
    best = await _fastest_laps(found["session_key"])
    rows = [
        {
            **drivers[car],
            "lap_number": lap["lap_number"],
            "lap_time": round(lap["lap_duration"], 3),
        }
        for car, lap in best.items()
        if car in drivers
    ]
    rows.sort(key=lambda r: r["lap_time"])
    return {"season": result["season"], "round": result["round"], "name": result["name"],
            "session": session, "available": available, "drivers": rows}


async def _lap_trace(session_key: int, lap: dict) -> dict:
    """Telemetry of one lap with time and distance from the start of the lap."""
    start = datetime.fromisoformat(lap["date_start"])
    end = start + timedelta(seconds=lap["lap_duration"])
    window = {
        "session_key": session_key,
        "driver_number": lap["driver_number"],
        "date>": start.isoformat(),
        "date<": end.isoformat(),
    }
    cars, locations = await asyncio.gather(
        openf1.get("car_data", **window), openf1.get("location", **window)
    )
    if len(cars) < 50:
        raise HTTPException(404, "OpenF1 has no car telemetry for this lap.")

    t0, duration = start.timestamp(), lap["lap_duration"]
    t = np.array([_ts(c["date"]) - t0 for c in cars])
    speed = np.array([c["speed"] or 0 for c in cars], dtype=float)
    # Pin the line crossings: same speed at t=0 and t=lap time as the nearest sample
    t_full = np.concatenate([[0], t, [duration]])
    v_full = np.concatenate([[speed[0]], speed, [speed[-1]]]) / 3.6  # km/h -> m/s
    # Distance = integral of speed over time (trapezoid rule)
    d_full = np.concatenate([[0], np.cumsum((v_full[1:] + v_full[:-1]) / 2 * np.diff(t_full))])

    return {
        "lap": lap,
        "t": t_full,
        "d": d_full,
        "samples": cars,
        "location_t": np.array([_ts(p["date"]) - t0 for p in locations]),
        "locations": locations,
    }


def _compare_traces(a: dict, b: dict) -> dict:
    """The maths of a head-to-head, from two laps' time ("t") and distance ("d") arrays.

    Both laps are scaled to the same length, so the same corner is at the same
    distance. Returns that length, the scaled distances, the delta (time B needed
    to reach each point minus time A needed: > 0 means A is ahead) on a
    DELTA_STEP grid, and who was quicker through each of MINI_SECTORS parts.
    """
    length = float(np.mean([a["d"][-1], b["d"][-1]]))
    d_a = a["d"] * (length / a["d"][-1])
    d_b = b["d"] * (length / b["d"][-1])

    grid = np.arange(0, length, DELTA_STEP)
    delta = np.interp(grid, d_b, b["t"]) - np.interp(grid, d_a, a["t"])

    edges = np.linspace(0, length, MINI_SECTORS + 1)
    sector_a = np.diff(np.interp(edges, d_a, a["t"]))
    sector_b = np.diff(np.interp(edges, d_b, b["t"]))
    mini_sectors = [
        {
            "start": round(float(edges[i])),
            "end": round(float(edges[i + 1])),
            # Who got through this part of the lap quicker, and by how much
            "faster": "a" if sector_a[i] <= sector_b[i] else "b",
            "gain": round(float(abs(sector_a[i] - sector_b[i])), 3),
        }
        for i in range(MINI_SECTORS)
    ]
    return {"length": length, "d_a": d_a, "d_b": d_b, "grid": grid, "delta": delta, "mini_sectors": mini_sectors}


@router.get("/{year}/{rnd}/compare")
async def compare(
    year: str = Path(pattern=r"^\d{4}$"),
    rnd: str = Path(pattern=r"^\d{1,2}$"),
    session: str = SESSION_PARAM,
    a: str = Query(pattern=r"^\d{1,2}$"),
    b: str = Query(pattern=r"^\d{1,2}$"),
):
    result, found, drivers, _ = await _weekend(year, rnd, session)
    key = found["session_key"]
    best = await _fastest_laps(key)
    for car in (a, b):
        if car not in best or car not in drivers:
            raise HTTPException(404, f"No timed lap for car {car} in this session.")
    traces = await asyncio.gather(_lap_trace(key, best[a]), _lap_trace(key, best[b]))

    maths = _compare_traces(*traces)
    for tr, d in zip(traces, (maths["d_a"], maths["d_b"]), strict=True):
        tr["d"] = d

    # Track map from A's position data; each point gets A's distance at that moment
    ta = traces[0]
    track_d = np.interp(ta["location_t"], ta["t"], ta["d"])

    def driver_payload(car: str, tr: dict) -> dict:
        lap, samples = tr["lap"], tr["samples"]
        d = tr["d"][1:-1]  # drop the two pinned line-crossing points
        return {
            **drivers[car],
            "lap_number": lap["lap_number"],
            "lap_time": round(lap["lap_duration"], 3),
            "sectors": [lap.get(f"duration_sector_{i}") for i in (1, 2, 3)],
            "speed_trap": lap.get("st_speed"),
            "trace": {
                "distance": [round(float(x), 1) for x in d],
                "speed": [s["speed"] for s in samples],
                "throttle": [min(s["throttle"] or 0, 100) for s in samples],
                "brake": [1 if (s["brake"] or 0) > 0 else 0 for s in samples],
                "gear": [s["n_gear"] for s in samples],
            },
        }

    return {
        "season": result["season"],
        "round": result["round"],
        "name": result["name"],
        "session": session,
        "lap_length": round(maths["length"]),
        "drivers": [driver_payload(a, traces[0]), driver_payload(b, traces[1])],
        "delta": {
            "distance": maths["grid"].tolist(),
            "seconds": [round(float(x), 3) for x in maths["delta"]],
        },
        "track": {
            "x": [p["x"] for p in ta["locations"]],
            "y": [p["y"] for p in ta["locations"]],
            "distance": [round(float(x), 1) for x in track_d],
        },
        "mini_sectors": maths["mini_sectors"],
    }
