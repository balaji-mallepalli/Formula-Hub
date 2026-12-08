"""Shared test setup.

The tests never touch the internet, Gemini or Postgres:
- every HTTP request is blocked, so a call a test forgot to fake fails loudly
- Jolpica and OpenF1 are replaced by small hand-written responses
- OpenF1's disk cache points at a temporary folder, never the real one
"""

import httpx
import pytest
from fastapi.testclient import TestClient

from app import jolpica, openf1
from app.routers import standings


@pytest.fixture(autouse=True)
def no_network(monkeypatch, tmp_path):
    async def blocked(self, request, *args, **kwargs):
        raise RuntimeError(f"Network blocked in tests: {request.method} {request.url}")

    monkeypatch.setattr(httpx.AsyncClient, "send", blocked)
    monkeypatch.setattr(jolpica, "_cache", {})
    monkeypatch.setattr(openf1, "CACHE_DIR", tmp_path / "openf1")
    monkeypatch.setattr(standings, "PROGRESS_CACHE_DIR", tmp_path / "progress")


@pytest.fixture
def fake_jolpica(monkeypatch):
    """Fake Jolpica: fill the returned dict with {path: MRData}, e.g. {"2026/driverStandings": {...}}.
    A later page of a paged list is keyed "path@offset", e.g. "2026/results@100"."""
    responses: dict[str, dict] = {}

    async def get(path: str, offset: int = 0) -> dict:
        key = f"{path}@{offset}" if offset else path
        if key not in responses:
            raise AssertionError(f"Unexpected Jolpica request: {key}")
        return responses[key]

    monkeypatch.setattr(jolpica, "get", get)
    return responses


@pytest.fixture
def fake_openf1(monkeypatch):
    """Fake OpenF1: fill the returned dict with {endpoint: [rows]}; params are ignored."""
    responses: dict[str, list] = {}

    async def get(endpoint: str, refresh: bool = False, **params) -> list[dict]:
        return responses.get(endpoint, [])

    monkeypatch.setattr(openf1, "get", get)
    return responses


@pytest.fixture
def client():
    # Not used as a context manager, so the app's startup (database setup) doesn't run
    from app.main import app

    return TestClient(app)
