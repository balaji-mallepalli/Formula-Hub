"""Check that retrieval finds the right article for known questions.

    .venv\\Scripts\\python.exe -m scripts.eval_retrieval

Re-run after changing chunking, embeddings or the search query, to see if
retrieval got better or worse. A question passes when its expected article
(or one of its paragraphs, e.g. B1.6.2 for B1.6) is in the top results.
"""

import truststore

truststore.inject_into_ssl()

import sys  # noqa: E402

from app import rag  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

CASES = [
    ("How many points does the winner of a sprint get?", "A2.2"),
    ("What is the minimum weight of the car?", "C4.1"),
    ("What happens if a car is released unsafely from its pit stop?", "B1.6"),
    ("What are the parc fermé rules before the race?", "B3.5"),
    ("Can drivers overtake behind the safety car?", "B5.13"),
    ("What are the rules on track limits?", "B1.8"),
]


def matches(found: str, expected: str) -> bool:
    return found == expected or found.startswith(expected + ".")


def main():
    passed = 0
    for question, expected in CASES:
        results = rag.retrieve(question)
        articles = [r["article"] for r in results]
        rank = next((i for i, a in enumerate(articles, 1) if matches(a, expected)), None)
        passed += rank is not None
        status = f"PASS (rank {rank})" if rank else "FAIL"
        print(f"{status:14} {expected:6} {question}\n{'':21}got: {', '.join(articles)}")
    print(f"\n{passed}/{len(CASES)} questions found their article in the top {rag.TOP_K}.")


if __name__ == "__main__":
    main()
