"""Tools the assistant (Gemini) can call: the rulebook search plus live F1 data.

Each tool has
  - a declaration: name, description and JSON-schema parameters Gemini reads
    to decide when and how to call it
  - an implementation that returns a small JSON-friendly dict
The data tools reuse the same functions as our API endpoints (Jolpica + cache).
"""

import asyncio
from datetime import datetime, timezone

from fastapi import HTTPException
from google.genai import types

from app import rag
from app.routers import calendar, results, standings

SEASON = {
    "type": "string",
    "description": 'A four-digit year such as "2025", or "current" for this season.',
    "pattern": r"^(\d{4}|current)$",
}

DECLARATIONS = [
    types.FunctionDeclaration(
        name="search_regulations",
        description=(
            "Search the official FIA 2026 Formula 1 Regulations (Section A general provisions "
            "and points system, Section B sporting rules and penalties, Section C technical "
            "rules) and return the most relevant article excerpts. Use for ANY question about "
            "rules, penalties, procedures, points systems or car specifications."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "What to look for, in plain words, e.g. 'points awarded in a sprint'.",
                }
            },
            "required": ["query"],
        },
    ),
    types.FunctionDeclaration(
        name="get_driver_standings",
        description="Drivers' championship standings (position, points, wins, team) for a season.",
        parameters_json_schema={
            "type": "object",
            "properties": {"season": SEASON},
            "required": ["season"],
        },
    ),
    types.FunctionDeclaration(
        name="get_constructor_standings",
        description="Constructors' (teams') championship standings for a season.",
        parameters_json_schema={
            "type": "object",
            "properties": {"season": SEASON},
            "required": ["season"],
        },
    ),
    types.FunctionDeclaration(
        name="get_race_results",
        description=(
            "Full classification of one Grand Prix: finishing order, teams, grid, gaps, "
            "retirements, fastest lap and points. Use get_season_calendar first to find the "
            "round number of a race by name."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "season": SEASON,
                "round": {
                    "type": "string",
                    "description": 'Round number such as "5", or "last" for the most recent race.',
                    "pattern": r"^(\d{1,2}|last)$",
                },
            },
            "required": ["season", "round"],
        },
    ),
    types.FunctionDeclaration(
        name="get_season_calendar",
        description=(
            "All rounds of a season with race names, circuits, dates (UTC), whether each "
            "weekend has a sprint, and whether the race has already happened. Use it to find "
            "round numbers and to count remaining races or sprints."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {"season": SEASON},
            "required": ["season"],
        },
    ),
]

TOOLS = [types.Tool(function_declarations=DECLARATIONS)]


# ---- implementations -------------------------------------------------------
# They return plain dicts. Long lists are turned into short text lines to keep
# the prompt small (the free tier counts tokens).


def _search_regulations(query: str) -> dict:
    chunks = rag.retrieve(query)
    return {
        "excerpts": [
            {
                "article": c["article"],
                "heading": c["heading"],
                "document": f"{c['title']} ({c['issue']})",
                "page": c["page"],
                "text": c["content"],
            }
            for c in chunks
        ],
        "_sources": [rag.source_info(c) for c in chunks],  # for the UI, removed before Gemini sees it
    }


def _driver_standings(season: str) -> dict:
    data = asyncio.run(standings.driver_standings(year=season))
    return {
        "season": data["season"],
        "after_round": data["round"],
        "standings": [
            f"P{s['position']} {s['driver']['name']} ({s['team']['name'] if s['team'] else '-'}) "
            f"{s['points']:g} pts, {s['wins']} wins"
            for s in data["standings"]
        ],
    }


def _constructor_standings(season: str) -> dict:
    data = asyncio.run(standings.constructor_standings(year=season))
    return {
        "season": data["season"],
        "after_round": data["round"],
        "standings": [
            f"P{s['position']} {s['team']['name']} {s['points']:g} pts, {s['wins']} wins"
            for s in data["standings"]
        ],
    }


def _race_results(season: str, round: str) -> dict:
    data = asyncio.run(results.race_results(year=season, round=round))
    lines = []
    for r in data["results"]:
        fl = " (fastest lap)" if r["fastest_lap_rank"] == 1 else ""
        lines.append(
            f"{r['position']}. {r['driver']['name']} ({r['team']['name']}) "
            f"{r['time'] or r['status']}, started P{r['grid'] or 'pit lane'}, "
            f"{r['points']:g} pts{fl}"
        )
    return {
        "race": f"{data['season']} {data['name']} (round {data['round']}, {data['date']})",
        "classification": lines,
    }


def _season_calendar(season: str) -> dict:
    races = asyncio.run(calendar._fetch_season(season))
    now = datetime.now(timezone.utc).isoformat()
    return {
        "rounds": [
            f"R{r['round']} {r['name']} at {r['circuit']} - race {r['sessions'][-1]['start']}"
            f"{', sprint weekend' if any(s['name'] == 'Sprint' for s in r['sessions']) else ''}"
            f" - {'completed' if r['sessions'][-1]['start'] < now else 'upcoming'}"
            for r in races
        ]
    }


IMPLEMENTATIONS = {
    "search_regulations": _search_regulations,
    "get_driver_standings": _driver_standings,
    "get_constructor_standings": _constructor_standings,
    "get_race_results": _race_results,
    "get_season_calendar": _season_calendar,
}


def describe(name: str, args: dict) -> str:
    """Short text shown in the chat while a tool runs."""
    season = args.get("season", "")
    season = "this season's" if season == "current" else season
    return {
        "search_regulations": f'Searched the rulebook: "{args.get("query", "")}"',
        "get_driver_standings": f"Checked {season} driver standings",
        "get_constructor_standings": f"Checked {season} constructor standings",
        "get_race_results": f"Checked {season} results, round {args.get('round', '')}",
        "get_season_calendar": f"Checked the {season} calendar",
    }.get(name, name)


def execute(name: str, args: dict) -> tuple[dict, list[dict]]:
    """Run a tool. Returns (result for Gemini, regulation sources for the UI).

    Errors are returned to Gemini as {"error": ...} so it can explain or try
    something else, instead of crashing the chat.
    """
    func = IMPLEMENTATIONS.get(name)
    if func is None:
        return {"error": f"Unknown tool {name}"}, []
    try:
        result = func(**args)
    except HTTPException as e:
        return {"error": e.detail}, []
    except Exception as e:  # database down, Jolpica down, bad arguments ...
        return {"error": f"{type(e).__name__}: {e}"}, []
    sources = result.pop("_sources", [])
    return result, sources
