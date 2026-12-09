"""Retrieval over the FIA regulations (the "R" in RAG).

retrieve() finds the most relevant chunks with hybrid search:
  - vector search: chunks whose meaning is close to the question
  - keyword search: chunks containing the exact terms (DRS, parc fermé, ...)
  - both rankings merged with Reciprocal Rank Fusion (RRF)
The assistant (app/assistant.py) calls it through the search_regulations tool.
"""

import re

from app import llm
from app.db import pool

TOP_K = 6  # chunks given to the LLM
CANDIDATES = 20  # chunks taken from each search before merging
RRF_K = 60  # standard RRF constant: score = sum(1 / (60 + rank))

HYBRID_SQL = """
WITH vec AS (
    SELECT id, row_number() OVER (ORDER BY embedding <=> %(emb)s::vector) AS rank
    FROM chunks
    ORDER BY embedding <=> %(emb)s::vector
    LIMIT %(n)s
),
kw AS (
    SELECT id, row_number() OVER (ORDER BY ts_rank_cd(tsv, q) DESC) AS rank
    FROM chunks, websearch_to_tsquery('english', %(words)s) AS q
    WHERE tsv @@ q
    ORDER BY ts_rank_cd(tsv, q) DESC
    LIMIT %(n)s
),
fused AS (
    SELECT id, sum(1.0 / (%(rrf)s + rank)) AS score
    FROM (SELECT * FROM vec UNION ALL SELECT * FROM kw) AS both_lists
    GROUP BY id
)
SELECT c.article, c.heading, c.page, c.content, d.code, d.title, d.issue, d.source_url
FROM fused
JOIN chunks c USING (id)
JOIN documents d ON d.id = c.document_id
ORDER BY fused.score DESC
LIMIT %(k)s
"""

def chunk_count() -> int:
    with pool().connection() as conn:
        return conn.execute("SELECT count(*) FROM chunks").fetchone()[0]


def _keyword_query(text: str) -> str:
    """'When can DRS be used?' -> 'When OR can OR DRS OR be OR used' (any word may match).

    Postgres drops stop words like 'when'/'can' itself; ranking rewards chunks
    that contain more of the words.
    """
    words = re.findall(r"[\w.]+", text)
    return " OR ".join(words) or "''"


def retrieve(question: str, k: int = TOP_K) -> list[dict]:
    [emb] = llm.embed([question], "RETRIEVAL_QUERY", quick=True)
    with pool().connection() as conn:
        cur = conn.execute(
            HYBRID_SQL,
            {"emb": emb, "words": _keyword_query(question), "n": CANDIDATES, "rrf": RRF_K, "k": k},
        )
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]


def source_info(chunk: dict) -> dict:
    """What the frontend needs to show a citation chip."""
    return {
        "article": chunk["article"],
        "heading": chunk["heading"],
        "section": f"{chunk['title']} · {chunk['issue']}",
        "page": chunk["page"],
        "url": f"{chunk['source_url']}#page={chunk['page']}",
    }
