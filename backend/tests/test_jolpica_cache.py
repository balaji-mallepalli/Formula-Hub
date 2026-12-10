"""The Jolpica client: retries, the Postgres copy and serving old copies when Jolpica refuses."""

import asyncio
import time

import httpx
import pytest
from fastapi import HTTPException

from app import db, jolpica

REAL_SEND = httpx.AsyncClient.send  # saved before conftest blocks the network
MRDATA = {"total": "1", "RaceTable": {"Races": []}}


class Answers(list):
    """Responses to give in turn, plus `calls`: the paths asked for."""

    calls: list[str]


@pytest.fixture
def jolpica_answers(monkeypatch):
    """Jolpica answers with each response in the returned list in turn (repeating the last one).
    The list `calls` records every path asked for."""
    answers = Answers()
    calls = answers.calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return answers[min(len(calls), len(answers)) - 1]

    transport = httpx.MockTransport(handler)

    async def send(self, request, *args, **kwargs):
        return await REAL_SEND(httpx.AsyncClient(transport=transport), request, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    monkeypatch.setattr(jolpica, "MIN_SPACING", 0)
    monkeypatch.setattr(jolpica, "RETRY_WAIT", 0)
    return answers


def ok(data=MRDATA):
    return httpx.Response(200, json={"MRData": data})


def busy():
    return httpx.Response(429, headers={"Retry-After": "0"}, text="Too Many Requests")


def test_a_refusal_is_retried(jolpica_answers):
    jolpica_answers += [busy(), ok()]
    assert asyncio.run(jolpica.get("2026/results")) == MRDATA
    assert len(jolpica_answers.calls) == 2


def test_a_refusal_without_a_copy_gives_a_plain_message(jolpica_answers):
    jolpica_answers.append(busy())
    with pytest.raises(HTTPException) as e:
        asyncio.run(jolpica.get("2026/results"))
    assert e.value.status_code == 503
    assert e.value.detail == jolpica.BUSY  # no Jolpica URL or httpx text on the page


def test_a_refusal_serves_the_last_copy_however_old(jolpica_answers, monkeypatch):
    old = {"total": "7"}
    monkeypatch.setitem(jolpica._cache, "2026/results", (time.time() - 3600, old))
    jolpica_answers.append(busy())
    assert asyncio.run(jolpica.get("2026/results")) == old


def test_a_current_copy_needs_no_request(jolpica_answers, monkeypatch):
    monkeypatch.setitem(jolpica._cache, "2026/results", (time.time(), MRDATA))
    assert asyncio.run(jolpica.get("2026/results")) == MRDATA
    assert jolpica_answers.calls == []


def test_finished_seasons_are_kept_for_weeks():
    year = jolpica.datetime.now(jolpica.UTC).year
    assert jolpica.fresh_for(f"{year - 1}/results", 600) == jolpica.FINISHED_SEASON_SECONDS
    assert jolpica.fresh_for(f"{year}/results", 600) == 600
    assert jolpica.fresh_for("drivers/alonso/results/1", 600) == 600  # careers grow


# --- the Postgres copy ------------------------------------------------------------------------


@pytest.fixture
def store(database, monkeypatch):
    db.execute("TRUNCATE jolpica_cache")
    monkeypatch.setattr(jolpica, "STORE_ENABLED", True)
    monkeypatch.setattr(jolpica, "_store_down_until", 0.0)


@pytest.mark.usefixtures("store")
def test_answers_outlive_a_restart(jolpica_answers, monkeypatch):
    jolpica_answers.append(ok())
    asyncio.run(jolpica.get("2026/results", offset=100))

    monkeypatch.setattr(jolpica, "_cache", {})  # a restart empties memory
    assert asyncio.run(jolpica.get("2026/results", offset=100)) == MRDATA
    assert len(jolpica_answers.calls) == 1  # the second came from Postgres


@pytest.mark.usefixtures("store")
def test_an_old_database_copy_is_served_when_jolpica_refuses(jolpica_answers, monkeypatch):
    jolpica._db_save("2026/results", time.time() - 3600, MRDATA)
    jolpica_answers.append(busy())
    assert asyncio.run(jolpica.get("2026/results")) == MRDATA
    assert len(jolpica_answers.calls) == 2  # it did ask (and retry) first


def test_a_database_failure_falls_back_to_memory_only(jolpica_answers, monkeypatch):
    def broken(*args):
        raise jolpica.psycopg.OperationalError("database is down")

    monkeypatch.setattr(jolpica, "STORE_ENABLED", True)
    monkeypatch.setattr(jolpica, "_store_down_until", 0.0)
    monkeypatch.setattr(jolpica, "_db_load", broken)
    jolpica_answers.append(ok())
    assert asyncio.run(jolpica.get("2026/results")) == MRDATA
    assert jolpica._store_down_until > time.time()  # and the database is skipped for a while
