"""GET /api/replay/{year}/{round}: the race lap by lap, for an animated leaderboard.

Built from OpenF1 lap times:
  - a driver finishes lap N when they start lap N+1 (or start + duration for
    their last lap), so we know the exact time each car crossed the line
  - order after lap N = order in which cars crossed the line to finish lap N
  - gap = how long after the leader they crossed it; lapped cars show "+1 lap"
Tyres come from OpenF1 stints, pit stops from /pit, Safety Car / VSC / red
flags from race control. Retired cars drop to the bottom as "OUT".
This is the on-track order: penalties applied after the race aren't included.

Track map: instead of downloading every car's GPS trace (tens of MB per race),
each car's position is worked out from its lap timing. A car 40% of the way
through its current lap (by time) is placed where the reference lap - the
winner's fastest lap, from OpenF1 /location - was 40% of the way through.
"""

import bisect
from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Path

from app import openf1, race_events
from app.routers.results import race_results
from app.routers.strategy import _find_session_key

router = APIRouter(prefix="/api/replay", tags=["replay"])


def _ts(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


def _line_crossings(laps: list[dict], total_laps: int) -> dict[str, dict[int, float]]:
    """car number -> {lap number: time (unix seconds) the car finished that lap}."""
    starts = defaultdict(dict)
    durations = defaultdict(dict)
    for lap in laps:
        car = str(lap["driver_number"])
        if lap.get("date_start"):
            starts[car][lap["lap_number"]] = _ts(lap["date_start"])
        if lap.get("lap_duration"):
            durations[car][lap["lap_number"]] = lap["lap_duration"]

    crossings = defaultdict(dict)
    for car, car_starts in starts.items():
        for n, start in car_starts.items():
            if n > total_laps:
                continue  # the slow-down lap after the chequered flag
            if n + 1 in car_starts:
                crossings[car][n] = car_starts[n + 1]
            elif n in durations[car]:
                crossings[car][n] = start + durations[car][n]
    return crossings


def _timelines(laps: list[dict], crossings: dict[str, dict[int, float]]) -> tuple[float, dict[str, list[float]]]:
    """Race start, and car number -> [start of lap 1, end of lap 1, end of lap 2, ...]
    in seconds since the start. Missing crossings are filled in evenly."""
    lap1 = {
        str(lap["driver_number"]): _ts(lap["date_start"])
        for lap in laps
        if lap["lap_number"] == 1 and lap.get("date_start")
    }
    first_crossings = [min(c.values()) for c in crossings.values() if c]
    race_start = min(lap1.values()) if lap1 else min(first_crossings) - 120
    timelines = {}
    for car, car_crossings in crossings.items():
        if not car_crossings:
            continue
        times = [lap1.get(car, race_start)] + [car_crossings.get(n) for n in range(1, max(car_crossings) + 1)]
        for i, t in enumerate(times):
            if t is None:  # no data for this lap: halfway between the known neighbours
                j = next(k for k in range(i + 1, len(times)) if times[k] is not None)
                times[i] = times[i - 1] + (times[j] - times[i - 1]) / (j - i + 1)
        timelines[car] = [round(t - race_start, 2) for t in times]
    return race_start, timelines


async def _track_outline(session_key: int, laps: list[dict], car: str) -> dict | None:
    """Positions along this car's fastest lap, each with how far through the lap
    (0..1, by time) the car was. Used to place every car on the track map."""
    own = [
        lap for lap in laps
        if str(lap["driver_number"]) == car and lap.get("lap_duration") and lap.get("date_start")
    ]
    if not own:
        return None
    lap = min(own, key=lambda lap: lap["lap_duration"])
    start = datetime.fromisoformat(lap["date_start"])
    duration = lap["lap_duration"]
    points = await openf1.get(
        "location",
        session_key=session_key,
        driver_number=lap["driver_number"],
        **{"date>": start.isoformat(), "date<": (start + timedelta(seconds=duration)).isoformat()},
    )
    if len(points) < 50:
        return None
    t0 = start.timestamp()
    return {
        "x": [p["x"] for p in points],
        "y": [p["y"] for p in points],
        "fraction": [round(min(1, max(0, (_ts(p["date"]) - t0) / duration)), 4) for p in points],
    }


def _race_events(messages: list[dict]) -> dict[int, list[str]]:
    """Lap number -> notable race control messages (Safety Car, VSC, red flag)."""
    events = defaultdict(list)
    for m in messages:
        lap, text = m.get("lap_number"), m.get("message") or ""
        if not lap:
            continue
        if m.get("category") == "SafetyCar" or m.get("flag") == "RED":
            if text not in events[lap]:
                events[lap].append(text)
    return events


def _tyre_on_lap(stints: list[dict], lap: int) -> tuple[str | None, int | None]:
    for s in stints:
        end = s.get("lap_end") or 10_000
        if s["lap_start"] <= lap <= end:
            return (s.get("compound") or "UNKNOWN").upper(), (s.get("tyre_age_at_start") or 0) + lap - s["lap_start"]
    return None, None


def _build_frames(
    drivers: dict[str, dict],
    classified: set[str],
    crossings: dict[str, dict[int, float]],
    stints_by_car: dict[str, list[dict]],
    pit_laps: dict[str, set[int]],
    events: dict[int, list[str]],
    race_start: float,
    total_laps: int,
) -> list[dict]:
    """One frame per lap: the order when the leader finished that lap, with gaps,
    laps down, tyres and pit stops; retired cars at the bottom as "out"."""
    # Leader's line-crossing times, to work out how many laps down a car is
    leader_times = sorted(
        min(c[n] for c in crossings.values() if n in c)
        for n in range(1, total_laps + 1)
        if any(n in c for c in crossings.values())
    )

    frames = []
    previous_order: list[str] = []

    def last_lap(car: str, n: int) -> int | None:
        """The last lap (<= n) this car completed, or None."""
        done = [lap for lap in crossings.get(car, {}) if lap <= n]
        return max(done) if done else None

    for n in range(1, total_laps + 1):
        # Running = completed lap n, or a classified car that is laps down at the end.
        # Order: more laps completed first, then who crossed the line earlier.
        running = []
        for car in drivers:
            lap = n if n in crossings.get(car, {}) else None
            if lap is None and car in classified:
                lap = last_lap(car, n)
            if lap is not None:
                running.append((car, lap))
        running.sort(key=lambda cl: (-cl[1], crossings[cl[0]][cl[1]]))
        if not running:
            continue
        running_cars = [car for car, _ in running]
        # Retired cars drop out: keep their last order at the bottom
        out = [car for car in previous_order if car not in running_cars] + [
            car for car in drivers if car not in running_cars and car not in previous_order
        ]
        leader_time = crossings[running[0][0]][n]
        rows = []
        for i, (car, lap) in enumerate(running):
            t = crossings[car][lap]
            # Laps the leader had completed when this car crossed the line
            # A finisher still on an earlier lap (it never crossed again) is at least n - lap down
            laps_down = max(0, bisect.bisect_left(leader_times, t) - lap, n - lap)
            compound, age = _tyre_on_lap(stints_by_car.get(car, []), lap)
            prev_car, prev_lap = running[i - 1] if i else (None, None)
            same_lap = laps_down == 0 and lap == n
            rows.append(
                {
                    "number": car,
                    # Time gaps only make sense on the lead lap; lapped cars show "+N laps"
                    "gap": round(t - leader_time, 3) if i and same_lap else None,
                    "laps_down": laps_down,
                    "interval": (
                        round(t - crossings[prev_car][prev_lap], 3)
                        if i and same_lap and prev_lap == n
                        else None
                    ),
                    "pit": lap == n and n in pit_laps.get(car, ()),
                    "compound": compound,
                    "tyre_age": age,
                }
            )
        rows += [{"number": car, "out": True} for car in out]
        frames.append(
            {
                "lap": n,
                # Seconds since the start when the leader finished this lap (for the track map)
                "time": round(leader_time - race_start, 2),
                "order": rows,
                "events": events.get(n, []),
            }
        )
        previous_order = running_cars + out
    return frames


# The path variable is "rnd", not "round", so it doesn't hide Python's round()
@router.get("/{year}/{rnd}")
async def race_replay(
    year: str = Path(pattern=r"^\d{4}$"),
    rnd: str = Path(pattern=r"^\d{1,2}$"),
):
    result = await race_results(year=year, round=rnd)
    session_key = await _find_session_key(int(year), result["date"])
    laps = await openf1.get("laps", session_key=session_key)
    stints = await openf1.get("stints", session_key=session_key)
    pits = await openf1.get("pit", session_key=session_key)
    messages = await openf1.get("race_control", session_key=session_key)

    total_laps = result["results"][0]["laps"]
    crossings = _line_crossings(laps, total_laps)
    stints_by_car = defaultdict(list)
    for s in stints:
        if s.get("lap_start") is not None:
            stints_by_car[str(s["driver_number"])].append(s)
    pit_laps = defaultdict(set)
    for p in pits:
        pit_laps[str(p["driver_number"])].add(p["lap_number"])
    events = _race_events(messages)
    race_start, timelines = _timelines(laps, crossings)
    track = await _track_outline(session_key, laps, result["results"][0]["number"])

    drivers = {
        r["number"]: {"number": r["number"], **r["driver"], "team": r["team"]}
        for r in result["results"]
    }
    # Classified finishers (incl. lapped cars) are never "out", even if they
    # never complete the last lap(s) because the leader finished first
    classified = {r["number"] for r in result["results"] if r["position"].isdigit()}
    frames = _build_frames(
        drivers, classified, crossings, stints_by_car, pit_laps, events, race_start, total_laps
    )

    return {
        "season": result["season"],
        "round": result["round"],
        "name": result["name"],
        "total_laps": total_laps,
        "drivers": drivers,
        "laps": frames,
        "track": track,
        "timelines": timelines,
        # Penalties, investigations, retirements etc., for markers on the lap bar
        "events": [
            e for e in race_events.build(messages, pits, result["results"]) if e["group"] in race_events.KEY_GROUPS
        ],
    }
