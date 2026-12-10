"""Shared test setup.

The tests never touch the internet, Gemini or the real database:
- every HTTP request is blocked, so a call a test forgot to fake fails loudly
- Jolpica and OpenF1 are replaced by small hand-written responses
- the disk caches point at a temporary folder, never the real ones
- account tests use their own f1hub_test database (see `database` below)
"""

import os

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from app import auth, config, db, jolpica, openf1
from app.routers import recap, standings


@pytest.fixture(autouse=True)
def no_network(monkeypatch, tmp_path):
    async def blocked(self, request, *args, **kwargs):
        raise RuntimeError(f"Network blocked in tests: {request.method} {request.url}")

    monkeypatch.setattr(httpx.AsyncClient, "send", blocked)
    monkeypatch.setattr(jolpica, "_cache", {})
    monkeypatch.setattr(jolpica, "STORE_ENABLED", False)
    monkeypatch.setattr(recap, "STORE_ENABLED", False)
    monkeypatch.setattr(recap, "_memory", {})
    monkeypatch.setattr(recap, "_today", {"day": None, "count": 0})
    monkeypatch.setattr(openf1, "CACHE_DIR", tmp_path / "openf1")
    monkeypatch.setattr(standings, "PROGRESS_CACHE_DIR", tmp_path / "progress")


@pytest.fixture
def fake_jolpica(monkeypatch):
    """Fake Jolpica: fill the returned dict with {path: MRData}, e.g. {"2026/driverStandings": {...}}.
    A later page of a paged list is keyed "path@offset", e.g. "2026/results@100"."""
    responses: dict[str, dict] = {}

    async def get(path: str, offset: int = 0, limit: int = jolpica.PAGE_SIZE, cache_seconds: float = 0) -> dict:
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


# --- the database (accounts, predictions, saved chats) ------------------------------------
# A separate f1hub_test database on the same Postgres server, so tests never touch
# real data. Without Postgres the tests that need it are skipped; CI sets REQUIRE_DB=1
# so there they fail instead.

TEST_DB = "f1hub_test"
TEST_SECRET = "test-signing-key-that-is-long-enough-for-hs256"


@pytest.fixture(scope="session")
def _test_database():
    base = os.environ.get("DATABASE_URL") or config.DATABASE_URL
    url = base.rsplit("/", 1)[0] + "/" + TEST_DB
    try:
        with psycopg.connect(base, autocommit=True, connect_timeout=3) as conn:
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)).fetchone():
                conn.execute(f'CREATE DATABASE "{TEST_DB}"')
    except psycopg.OperationalError as e:
        if os.environ.get("REQUIRE_DB"):
            pytest.fail(f"Postgres is required for these tests but isn't reachable: {e}")
        pytest.skip("Postgres isn't running (docker compose up -d): skipping the account tests")

    original = db.DATABASE_URL
    db.close_pool()
    db.DATABASE_URL = url
    db.init_db()
    yield url
    db.close_pool()
    db.DATABASE_URL = original


@pytest.fixture
def database(_test_database, monkeypatch):
    """An empty set of account tables, fast password hashing and a fixed signing key."""
    db.execute("TRUNCATE users, predictions, chats RESTART IDENTITY CASCADE")
    monkeypatch.setattr(auth, "BCRYPT_ROUNDS", 4)
    monkeypatch.setattr(auth, "_secret", TEST_SECRET)
    monkeypatch.setattr(auth, "_failures", {})


def sign_up(client, name="Sai", email="sai@example.com", password="password123") -> dict:
    """Register an account and return the Authorization header for it."""
    r = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
