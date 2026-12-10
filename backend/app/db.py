"""Postgres + pgvector: connection pool and schema."""

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import DATABASE_URL, EMBED_DIM

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;

-- One row per regulation PDF (Section A, B, C ...)
CREATE TABLE IF NOT EXISTS documents (
    id         SERIAL PRIMARY KEY,
    code       TEXT NOT NULL,          -- "A", "B", "C"
    title      TEXT NOT NULL,
    issue      TEXT NOT NULL,
    file_name  TEXT NOT NULL UNIQUE,
    source_url TEXT NOT NULL
);

-- One row per article (or piece of a long article)
CREATE TABLE IF NOT EXISTS chunks (
    id          SERIAL PRIMARY KEY,
    document_id INT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    article     TEXT NOT NULL,         -- e.g. "B7.3"
    heading     TEXT NOT NULL,
    page        INT NOT NULL,          -- 1-based PDF page where the chunk starts
    content     TEXT NOT NULL,
    embedding   vector({EMBED_DIM}) NOT NULL,
    -- Keyword search column, kept up to date by Postgres automatically
    tsv         tsvector GENERATED ALWAYS AS
                (to_tsvector('english', heading || ' ' || content)) STORED
);

CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);

-- Accounts (favourites are Jolpica ids, e.g. "max_verstappen", "red_bull")
CREATE TABLE IF NOT EXISTS users (
    id               SERIAL PRIMARY KEY,
    email            TEXT NOT NULL UNIQUE,   -- always lower-case
    name             TEXT NOT NULL,
    password_hash    TEXT,                   -- NULL: signs in with Google only
    favourite_driver TEXT,
    favourite_team   TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Added with "Sign in with Google" (databases made before it get them here):
-- google_sub is Google's id for the person, linked on their first Google sign-in
ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub TEXT UNIQUE;
ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL;

-- One row per player per race: driver ids picked for the podium, pole and fastest lap.
-- Scores aren't stored: they're worked out from the results, so penalties re-score.
CREATE TABLE IF NOT EXISTS predictions (
    user_id     INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season      INT NOT NULL,
    round       INT NOT NULL,
    p1          TEXT NOT NULL,
    p2          TEXT NOT NULL,
    p3          TEXT NOT NULL,
    pole        TEXT NOT NULL,
    fastest_lap TEXT NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, season, round)
);

-- Ask AI conversations of signed-in users
CREATE TABLE IF NOT EXISTS chats (
    id         SERIAL PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    messages   JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS chats_user_idx ON chats (user_id, updated_at DESC);

-- Jolpica answers (see app/jolpica.py), so restarts and the free plan's sleeps
-- don't refetch everything. Rows untouched for 90 days are removed at startup.
CREATE TABLE IF NOT EXISTS jolpica_cache (
    key        TEXT PRIMARY KEY,          -- e.g. "2026/results@100"
    fetched_at TIMESTAMPTZ NOT NULL,
    data       JSONB NOT NULL
);
DELETE FROM jolpica_cache WHERE fetched_at < now() - interval '90 days';

-- AI-written race recaps (see app/routers/recap.py), written once per race.
-- version: a new prompt version writes them again; model: which AI wrote it.
CREATE TABLE IF NOT EXISTS race_recaps (
    season     INT NOT NULL,
    round      INT NOT NULL,
    version    INT NOT NULL,
    model      TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    text       TEXT NOT NULL,
    PRIMARY KEY (season, round, version)
);
"""

_pool: ConnectionPool | None = None


def _configure(conn):
    register_vector(conn)  # lets psycopg send/receive Python lists as `vector`


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            DATABASE_URL, min_size=1, max_size=5, configure=_configure, open=True,
            timeout=5,  # fail fast if Postgres isn't running
        )
    return _pool


def init_db() -> None:
    """Create the extension, tables and indexes if they don't exist yet.

    Uses a plain connection: pooled connections need the `vector` type to
    exist already (see _configure), which this is what creates.
    """
    with psycopg.connect(DATABASE_URL, autocommit=True, connect_timeout=5) as conn:
        conn.execute(SCHEMA)


# Small helpers for the account tables. They're blocking, so async endpoints
# call them through fastapi.concurrency.run_in_threadpool.


def fetch_one(sql: str, params: tuple | dict = ()) -> dict | None:
    with pool().connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def fetch_all(sql: str, params: tuple | dict = ()) -> list[dict]:
    with pool().connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def execute(sql: str, params: tuple | dict = ()) -> int:
    """Run a statement that returns no rows; gives the number of rows it changed."""
    with pool().connection() as conn:
        return conn.execute(sql, params).rowcount
