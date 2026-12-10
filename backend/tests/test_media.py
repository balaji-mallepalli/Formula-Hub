"""Driver photos: {code: formula1.com URL} from OpenF1's driver lists."""

from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app import openf1
from app.routers import media

THIS_YEAR = datetime.now(timezone.utc).year


def driver(code, url):
    return {"name_acronym": code, "headshot_url": url}


@pytest.fixture
def openf1_by_params(monkeypatch):
    """Fake OpenF1 that answers by year / session_key."""
    sessions, drivers = {}, {}

    async def get(endpoint, refresh=False, **params):
        if endpoint == "sessions":
            return sessions.get(params["year"], [])
        return drivers.get(params["session_key"], [])

    monkeypatch.setattr(openf1, "get", get)
    monkeypatch.setattr(media, "_cache", {"at": 0.0, "data": None})
    return sessions, drivers


def race(key, day):
    return {"session_key": key, "date_start": f"{day}T13:00:00+00:00"}


def test_newer_seasons_win_and_missing_photos_are_skipped(client, openf1_by_params):
    sessions, drivers = openf1_by_params
    sessions[2023] = [race(1, "2023-03-05"), race(2, "2023-11-26")]
    sessions[THIS_YEAR] = [race(3, f"{THIS_YEAR}-03-08"), race(4, "2999-12-01")]  # the second not held yet
    drivers[1] = [driver("VER", "old-ver.png"), driver("VET", "vet.png")]
    drivers[2] = [driver("VER", "old-ver-2.png"), driver("NOR", None)]
    drivers[3] = [driver("VER", "new-ver.png"), driver("NOR", "nor.png")]
    drivers[4] = [driver("VER", "future.png")]

    r = client.get("/api/media/headshots")
    assert r.status_code == 200
    assert r.json() == {"VER": "new-ver.png", "VET": "vet.png", "NOR": "nor.png"}


def test_openf1_failure_gives_no_photos_not_an_error(client, monkeypatch):
    async def down(endpoint, refresh=False, **params):
        raise HTTPException(502, "OpenF1 request failed")

    monkeypatch.setattr(openf1, "get", down)
    monkeypatch.setattr(media, "_cache", {"at": 0.0, "data": None})
    r = client.get("/api/media/headshots")
    assert (r.status_code, r.json()) == (200, {})
