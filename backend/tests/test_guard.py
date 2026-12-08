"""The test setup itself: nothing may reach the internet or the real OpenF1 cache."""

import pytest

from app import openf1
from app.config import BACKEND_DIR


def test_unfaked_requests_are_blocked(client):
    with pytest.raises(RuntimeError, match="Network blocked in tests"):
        client.get("/api/standings/2026/drivers")


def test_openf1_cache_is_a_temporary_folder():
    assert not openf1.CACHE_DIR.is_relative_to(BACKEND_DIR)
