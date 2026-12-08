"""The test setup itself: nothing may reach the internet or the real OpenF1 cache."""

import pytest

from app import openf1
from app.config import BACKEND_DIR
from app.routers import standings


def test_unfaked_requests_are_blocked(client):
    with pytest.raises(RuntimeError, match="Network blocked in tests"):
        client.get("/api/standings/2026/drivers")


def test_disk_caches_are_temporary_folders():
    assert not openf1.CACHE_DIR.is_relative_to(BACKEND_DIR)
    assert not standings.PROGRESS_CACHE_DIR.is_relative_to(BACKEND_DIR)
