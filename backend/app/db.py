"""Postgres + pgvector: connection pool and schema."""

import psycopg
from pgvector.psycopg import register_vector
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
