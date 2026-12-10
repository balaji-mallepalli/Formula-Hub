"""Race recaps: a short written summary of a race, by an AI model, from our own data only.

The model never sees anything but the fact sheet built here, and is told to use
nothing else, so a recap can't invent a crash or a quote. Gains, gaps and the
championship are worked out here rather than left to the model.
"""

import re

VERSION = 1  # raise to have every recap written again (e.g. after improving the prompt)

SYSTEM = """You write short race recaps for Formula Hub, a Formula 1 fan site.

Rules:
- Use only the facts you are given. Never add anything that is not in them: no
  weather, tyre compounds, team radio, quotes, reasons for a retirement or a
  penalty beyond the words given, or comparisons with other races.
- Write 3 short paragraphs, about 150 words in all, in plain English for fans.
- No title, headings, lists, emoji or exclamation marks, and no hype words.
- Name a driver in full the first time, then by surname.
- Give times, gaps, laps and points exactly as written in the facts.
- Paragraph 1: the result. Paragraph 2: how the race unfolded (Safety Car,
  retirements, penalties, strategy, big gains). Paragraph 3: the championship
  if it is given, otherwise other notable finishes."""

_FINISHED = re.compile(r"^\d+$")


def _place(grid: int) -> str:
    return "the pit lane" if grid == 0 else f"P{grid}"


def _named(text: str, names: dict[str, str]) -> str:
    """Race control writes driver codes ("GAS"); the model gets names ("Pierre Gasly")."""
    return re.sub(r"\b[A-Z]{3}\b", lambda m: names.get(m.group(0), m.group(0)), text)


def facts(result: dict, events: list[dict], standings: list[dict], rounds: int | None = None) -> str:
    """The fact sheet for one race.

    result: from routers/results.race_results. events: from race_events.build
    (empty before 2023, when OpenF1 has no data). standings: the drivers'
    championship after this race, as [{position, points, driver}] (may be empty).
    rounds: races in the season, if known, so the last one can say so.
    """
    rows = result["results"]
    names = {r["driver"]["code"]: r["driver"]["name"] for r in rows}
    by_number = {int(r["number"]): r for r in rows}
    finishers = [r for r in rows if _FINISHED.match(r["position"])]
    winner = rows[0]
    of = f" of {rounds}" if rounds else ""
    last = rounds is not None and result["round"] == rounds
    lines = [
        f"Race: {result['season']} {result['name']} (round {result['round']}{of}) at {result['circuit']}, "
        f"{result['date']}, {winner['laps']} laps." + (" This was the last race of the season." if last else ""),
        "",
        "Top 10 (finish, driver, team, started, time or gap):",
    ]
    for r in finishers[:10]:
        lines.append(
            f"P{r['position']} {r['driver']['name']} ({r['team']['name']}), started {_place(r['grid'])}, "
            f"{r['time'] or r['status']}"
        )

    pole = next((r for r in rows if r["grid"] == 1), None)
    if pole:
        finish = f"finished P{pole['position']}" if _FINISHED.match(pole["position"]) else "did not finish"
        lines.append(f"Pole position: {pole['driver']['name']}, {finish}.")

    # Places gained or lost from the grid (pit-lane starts count from the back)
    changes = [
        ((r["grid"] or len(rows)) - int(r["position"]), r) for r in finishers
    ]
    gains = sorted((c for c in changes if c[0] >= 3), key=lambda c: -c[0])[:3]
    losses = sorted((c for c in changes if c[0] <= -3), key=lambda c: c[0])[:2]
    if gains:
        lines.append("Biggest gains: " + "; ".join(
            f"{r['driver']['name']} from {_place(r['grid'])} to P{r['position']} (+{n})" for n, r in gains
        ) + ".")
    if losses:
        lines.append("Biggest losses: " + "; ".join(
            f"{r['driver']['name']} from {_place(r['grid'])} to P{r['position']} ({n})" for n, r in losses
        ) + ".")

    fastest = next((r for r in rows if r["fastest_lap_rank"] == 1), None)
    if fastest:
        lines.append(f"Fastest lap: {fastest['driver']['name']}, {fastest['fastest_lap']}.")

    # Retirements: from the timeline when we have it (it knows the lap), else the classification
    out = [e for e in events if e["group"] == "retirement"]
    if events:
        retired = [f"{by_number[e['cars'][0]]['driver']['name']}: {e['text'].lower()}"
                   for e in out if e["cars"] and e["cars"][0] in by_number]
    else:
        retired = [f"{r['driver']['name']}: did not finish ({r['status'].lower()}, {r['laps']} laps done)"
                   for r in rows if not _FINISHED.match(r["position"])]
    lines += ["", "Did not finish: " + ("; ".join(retired) if retired else "everyone finished") + "."]

    if events:
        neutralised = [f"lap {e['lap']}: {e['text']}" for e in events
                       if e["kind"] in ("sc", "sc_end", "vsc", "vsc_end", "red_flag", "restart")]
        lines.append("Safety Car, VSC and red flags: " + ("; ".join(neutralised) if neutralised else "none") + ".")
        stewards = [f"lap {e['lap']}: {_named(e['text'], names)}" for e in events
                    if e["kind"] in ("penalty", "after_race", "disqualified", "reprimand")]
        lines.append("Stewards' decisions: " + ("; ".join(stewards) if stewards else "none") + ".")
        stops: dict[int, int] = {}
        for e in events:
            if e["group"] == "pit":
                stops[e["cars"][0]] = stops.get(e["cars"][0], 0) + 1
        if stops:
            lines.append("Pit stops in the top 10: " + ", ".join(
                f"{r['driver']['name']} {stops.get(int(r['number']), 0)}" for r in finishers[:10]
            ) + ".")

    if len(standings) >= 2:
        leader, second = standings[0], standings[1]
        title = (
            f"Final drivers' championship: {leader['driver']['name']} is the {result['season']} world champion with"
            if last else f"Drivers' championship after this race: {leader['driver']['name']} leads on"
        )
        lines += ["", (
            f"{title} {leader['points']:g} points, {leader['points'] - second['points']:g} ahead of "
            f"{second['driver']['name']} ({second['points']:g})."
        )]
        if len(standings) >= 3:
            third = standings[2]
            lines[-1] += f" {third['driver']['name']} is third on {third['points']:g}."
    return "\n".join(lines)
