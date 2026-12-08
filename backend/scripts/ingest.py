"""Load the FIA regulation PDFs into Postgres (chunks + embeddings).

Run from the backend folder:
    .venv\\Scripts\\python.exe -m scripts.ingest

Safe to re-run: each document's old chunks are replaced. When the FIA
publishes a new issue, update data/regulations/ and regulations.json, then re-run.
"""

import truststore

truststore.inject_into_ssl()  # Windows cert store (Avast HTTPS scanning)

import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

from app import llm  # noqa: E402
from app.chunking import chunk_pdf  # noqa: E402
from app.config import REGULATIONS_DIR  # noqa: E402
from app.db import init_db, pool  # noqa: E402

MAX_ITEMS = 100  # max texts per Gemini embedding request
# Free tier: 30,000 embedding tokens per minute. Stay a bit under it.
TOKENS_PER_MINUTE = 26_000


def _tokens(text: str) -> int:
    return len(text) // 3 + 1  # rough, deliberately high estimate (~4 chars per token)


class MinuteBudget:
    """Wait for the next minute window when this minute's token budget is used up."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.window_start = time.monotonic()
        self.used = 0

    def spend(self, tokens: int):
        if self.used + tokens > self.per_minute:
            wait = 61 - (time.monotonic() - self.window_start)
            if wait > 0:
                print(f"  free-tier budget used, waiting {wait:.0f}s ...")
                time.sleep(wait)
            self.window_start, self.used = time.monotonic(), 0
        self.used += tokens


budget = MinuteBudget(TOKENS_PER_MINUTE)


def _batches(texts: list[str]):
    """Group texts so each request stays within the item and token limits."""
    batch, size = [], 0
    for t in texts:
        if batch and (len(batch) == MAX_ITEMS or size + _tokens(t) > TOKENS_PER_MINUTE // 2):
            yield batch, size
            batch, size = [], 0
        batch.append(t)
        size += _tokens(t)
    if batch:
        yield batch, size


def ingest_document(reg: dict) -> int:
    chunks = chunk_pdf(str(REGULATIONS_DIR / reg["file"]), reg["code"])
    print(f"{reg['code']}: {len(chunks)} chunks, embedding ...")

    # Heading gives each chunk context ("B1 ... › Pit Lane") for better matches
    texts = [f"{c.heading}\n{c.content}" for c in chunks]
    vectors = []
    for batch, tokens in _batches(texts):
        budget.spend(tokens)
        vectors += llm.embed(batch, "RETRIEVAL_DOCUMENT")
        print(f"  {len(vectors)}/{len(chunks)}")

    with pool().connection() as conn, conn.transaction():
        doc_id = conn.execute(
            """
            INSERT INTO documents (code, title, issue, file_name, source_url)
            VALUES (%(code)s, %(title)s, %(issue)s, %(file)s, %(url)s)
            ON CONFLICT (file_name) DO UPDATE
               SET code = EXCLUDED.code, title = EXCLUDED.title,
                   issue = EXCLUDED.issue, source_url = EXCLUDED.source_url
            RETURNING id
            """,
            reg,
        ).fetchone()[0]
        conn.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO chunks (document_id, article, heading, page, content, embedding)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                [
                    (doc_id, c.article, c.heading, c.page, c.content, v)
                    for c, v in zip(chunks, vectors, strict=True)
                ],
            )
    return len(chunks)


def main():
    init_db()
    regs = json.loads((REGULATIONS_DIR / "regulations.json").read_text(encoding="utf-8"))
    only = set(sys.argv[1:])  # optional: "python -m scripts.ingest B" to redo one section
    total = 0
    for reg in regs:
        if not only or reg["code"] in only:
            total += ingest_document(reg)
    print(f"Done: {total} chunks stored.")


if __name__ == "__main__":
    main()
