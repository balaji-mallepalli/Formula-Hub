"""A race lap by lap in plain English: race control messages, pit stops and retirements.

OpenF1's race control feed is written in capitals for the timing screens, e.g.
  "FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 10 (GAS) - CAUSING A COLLISION (17:04:14)"
which becomes
  "5-second time penalty for GAS - causing a collision"  (cars: [10])

Each event: {lap, date, group, kind, text, cars}. Groups, for the page's filters:
  race          start, Safety Car, VSC, red flag, restart, chequered flag
  stewards      incidents noted, investigations, decisions, penalties served
  warning       black-and-white flags
  track_limits  deleted lap times
  pit           pit stops (from OpenF1 /pit)
  retirement    from the classification (Jolpica)
Blue flags, sector yellows and admin notices are left out.
"""

import re

KEY_GROUPS = ("race", "stewards", "warning", "retirement")  # what the replay marks

_TIME_SUFFIX = re.compile(r"\s*\(\d{2}:\d{2}:\d{2}\)\s*$")
_CAR = re.compile(r"\b(\d{1,2}) \(([A-Z]{3})\)")
_CARS_WORD = re.compile(r"\bCARS? (?=\d)")
_DELETED = re.compile(
    r"^CAR \d+ \(([A-Z]{3})\) (TIME [\d:.]+|LAP) DELETED - TRACK LIMITS AT TURN (\d+) LAP (\d+)"
)
# Words that stay in capitals after sentence-casing (driver codes are added per message)
_KEEP = {"SC", "VSC", "FIA", "DRS", "DSQ", "DNF"}


def cars_in(message: str) -> list[int]:
    """Car numbers named in a message: "CARS 41 (LIN) AND 10 (GAS)" -> [41, 10]."""
    return [int(n) for n, _ in _CAR.findall(message)]


def plain(message: str) -> str:
    """Race control capitals -> a readable sentence (driver codes stay in capitals)."""
    text = re.sub(r"^FIA STEWARDS:\s*", "", message.strip())
    text = _TIME_SUFFIX.sub("", text)

    deleted = _DELETED.match(text)
    if deleted:
        code, what, turn, lap = deleted.groups()
        thing = "time" if what.startswith("TIME") else ""
        return f"{code}: lap {lap} {thing} deleted, track limits at turn {turn}".replace("  ", " ")

    codes = {code for _, code in _CAR.findall(text)}
    text = _CARS_WORD.sub("", text)
    text = _CAR.sub(lambda m: m.group(2), text)  # "10 (GAS)" -> "GAS"
    text = re.sub(r"\b(\d+) SECOND\b", r"\1-SECOND", text)
    words = [w if w in codes or w in _KEEP else w.lower() for w in re.split(r"(\W+)", text)]
    text = "".join(words)
    return text[:1].upper() + text[1:]


def _classify(m: dict) -> tuple[str, str] | None:
    """(group, kind) of one race control message, or None to leave it out."""
    msg = (m.get("message") or "").upper()
    category, flag = m.get("category"), (m.get("flag") or "").upper()

    if category == "SessionStatus":
        return ("race", "start") if "STARTED" in msg else None
    if flag == "CHEQUERED":
        return "race", "chequered"
    if flag == "RED" or "RED FLAG" in msg:
        return "race", "red_flag"
    if category == "SafetyCar":
        virtual = "VSC" in msg or "VIRTUAL" in msg
        if "ENDING" in msg or "IN THIS LAP" in msg:
            return "race", "vsc_end" if virtual else "sc_end"
        return "race", "vsc" if virtual else "sc"
    if "RESUME" in msg or "STANDING START" in msg or "ROLLING START" in msg:
        return "race", "restart"
    if flag == "BLACK AND WHITE":
        return "warning", "black_and_white"
    if "DELETED" in msg and "TRACK LIMITS" in msg:
        return "track_limits", "deleted"
    if "PENALTY SERVED" in msg:
        return "stewards", "penalty_served"
    if "DISQUALIFIED" in msg:
        return "stewards", "penalty"
    if "PENALTY" in msg or "DRIVE THROUGH" in msg or "STOP AND GO" in msg:
        return "stewards", "penalty"
    if "REPRIMAND" in msg:
        return "stewards", "reprimand"
    if "INCIDENT" in msg or "FIA STEWARDS" in msg:
        if "NO FURTHER" in msg:
            return "stewards", "no_action"
        if "AFTER THE RACE" in msg:
            return "stewards", "after_race"
        if "UNDER INVESTIGATION" in msg:
            return "stewards", "investigation"
        return "stewards", "noted"
    return None


def _pit_text(p: dict) -> str:
    if p.get("stop_duration"):
        return f"Pit stop: {p['stop_duration']:.1f} s stationary"
    if p.get("pit_duration"):
        return f"Pit stop: {p['pit_duration']:.1f} s in the pit lane"
    return "Pit stop"


def _retirement(r: dict, total_laps: int) -> dict | None:
    """A car that didn't finish, from a classification row (see routers/results.py)."""
    pos, status = r["position"], r["status"]
    if pos.isdigit():
        return None
    number = int(r["number"])
    if pos == "W":
        return {"lap": 1, "kind": "did_not_start", "text": "Did not start", "cars": [number]}
    if pos == "D":
        return {"lap": total_laps, "kind": "disqualified", "text": "Disqualified", "cars": [number]}
    lap = min(r["laps"] + 1, total_laps)
    reason = "" if status.lower() in ("retired", "dnf") else f" ({status.lower()})"
    return {"lap": lap, "kind": "retired", "text": f"Retired on lap {lap}{reason}", "cars": [number]}


def build(messages: list[dict], pits: list[dict], results: list[dict]) -> list[dict]:
    """Every notable event of the race, in order."""
    events = []
    for m in messages:
        kind = _classify(m)
        if not kind or not m.get("lap_number"):
            continue
        message = m.get("message") or ""
        cars = cars_in(message) or ([m["driver_number"]] if m.get("driver_number") else [])
        text = "Session started" if kind[1] == "start" else plain(message)
        events.append(
            {"lap": m["lap_number"], "date": m.get("date"), "group": kind[0], "kind": kind[1], "text": text,
             "cars": cars}
        )

    for p in pits:
        if p.get("lap_number") and p.get("driver_number"):
            events.append(
                {"lap": p["lap_number"], "date": p.get("date"), "group": "pit", "kind": "pit",
                 "text": _pit_text(p), "cars": [p["driver_number"]]}
            )

    total_laps = results[0]["laps"] if results else 0
    for r in results:
        out = _retirement(r, total_laps)
        if out:
            group = "stewards" if out["kind"] == "disqualified" else "retirement"
            events.append({**out, "date": None, "group": group})

    # By lap, then time; retirements (no time) at the end of their lap
    events.sort(key=lambda e: (e["lap"], e["date"] or "~"))
    return events
