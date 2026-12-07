"""GET /api/replay/{year}/{round}: the race lap by lap, for an animated leaderboard.

Built from OpenF1 lap times:
  - a driver finishes lap N when they start lap N+1 (or start + duration for
    their last lap), so we know the exact time each car crossed the line
  - order after lap N = order in which cars crossed the line to finish lap N
  - gap = how long after the leader they crossed it; lapped cars show "+1 lap"
Tyres come from OpenF1 stints, pit stops from /pit, Safety Car / VSC / red
flags from race control. Retired cars drop to the bottom as "OUT".
This is the on-track order: penalties applied after the race aren't included.
"""

import bisect
from collections import defaultdict
from datetime import datetime

from fastapi import APIRouter, Path

from app import openf1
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

    drivers = {
        r["number"]: {"number": r["number"], **r["driver"], "team": r["team"]}
        for r in result["results"]
    }
    # Classified finishers (incl. lapped cars) are never "out", even if they
    # never complete the last lap(s) because the leader finished first
    classified = {r["number"] for r in result["results"] if r["position"].isdigit()}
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
            compound, age = _tyre_on_lap(stints_by_car[car], lap)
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
                    "pit": lap == n and n in pit_laps[car],
                    "compound": compound,
                    "tyre_age": age,
                }
            )
        rows += [{"number": car, "out": True} for car in out]
        frames.append({"lap": n, "order": rows, "events": events.get(n, [])})
        previous_order = running_cars + out

    return {
        "season": result["season"],
        "round": result["round"],
        "name": result["name"],
        "total_laps": total_laps,
        "drivers": drivers,
        "laps": frames,
    }
