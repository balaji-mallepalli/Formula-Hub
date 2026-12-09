"""Copy the ingested rulebook (documents + chunks, embeddings included) from the local
database to another one, e.g. Neon for the live site. No re-ingest, no Gemini quota.

    $env:TARGET_DATABASE_URL = "postgresql://...neon.tech/neondb?sslmode=require"
    .venv\\Scripts\\python.exe -m scripts.copy_rulebook            # into an empty database
    .venv\\Scripts\\python.exe -m scripts.copy_rulebook --replace  # replace a copy made before

The source is DATABASE_URL from backend/.env (the local Docker database by default).
The target's tables are created if needed. Accounts, predictions and chats are not copied.
"""

import truststore

truststore.inject_into_ssl()

import os  # noqa: E402
import sys  # noqa: E402

import psycopg  # noqa: E402
from pgvector.psycopg import register_vector  # noqa: E402

from app import db  # noqa: E402
from app.config import DATABASE_URL  # noqa: E402

DOCUMENT_COLUMNS = "id, code, title, issue, file_name, source_url"
CHUNK_COLUMNS = "id, document_id, article, heading, page, content, embedding"  # tsv is computed


def copy(source_url: str, target_url: str, replace: bool = False) -> tuple[int, int]:
    with psycopg.connect(source_url) as source:
        register_vector(source)
        documents = source.execute(f"SELECT {DOCUMENT_COLUMNS} FROM documents ORDER BY id").fetchall()
        chunks = source.execute(f"SELECT {CHUNK_COLUMNS} FROM chunks ORDER BY id").fetchall()
    if not chunks:
        raise SystemExit("The source database has no rulebook. Run: python -m scripts.ingest")

    with psycopg.connect(target_url, autocommit=True) as conn:
        conn.execute(db.SCHEMA)  # also creates the vector extension
    with psycopg.connect(target_url) as target:
        register_vector(target)
        existing = target.execute("SELECT count(*) FROM chunks").fetchone()[0]
        if existing and not replace:
            raise SystemExit(f"The target already has {existing} chunks. Add --replace to copy over them.")
        target.execute("TRUNCATE documents RESTART IDENTITY CASCADE")  # chunks go with them
        with target.cursor() as cur:
            cur.executemany(f"INSERT INTO documents ({DOCUMENT_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s)", documents)
            cur.executemany(f"INSERT INTO chunks ({CHUNK_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s)", chunks)
        # Ids were copied as they are, so move the id counters past them
        for table in ("documents", "chunks"):
            target.execute(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), (SELECT max(id) FROM {table}))")
    return len(documents), len(chunks)


def main():
    target_url = os.getenv("TARGET_DATABASE_URL", "").strip()
    if not target_url:
        raise SystemExit("Set TARGET_DATABASE_URL to the database to copy the rulebook into.")
    if target_url == DATABASE_URL:
        raise SystemExit("TARGET_DATABASE_URL is the source database itself.")
    documents, chunks = copy(DATABASE_URL, target_url, replace="--replace" in sys.argv)
    print(f"Copied {documents} documents and {chunks} chunks.")


if __name__ == "__main__":
    main()
