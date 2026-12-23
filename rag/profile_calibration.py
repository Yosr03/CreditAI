import json
import time
from pathlib import Path

from rag.vector_store import VectorStore
from rag.reranker import rerank, get_reranking_model
from rag.embeddings import get_embedding_model

ROOT = Path(__file__).resolve().parents[1]

SOURCE = (
    ROOT / "tests" / "fixtures" / "rag"
    / "retrieval_calibration.jsonl"
)

OUTPUT = (
    ROOT / "data" / "processed"
    / "calibration_scores.jsonl"
)


def main():

    rows = [
        json.loads(line)
        for line in SOURCE.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
    ]

    store = VectorStore.load()

    print("Loading models...")

    get_embedding_model()
    get_reranking_model()

    print("Models ready")
    print("Questions:", len(rows))

    results = []

    for row in rows:

        start = time.perf_counter()

        candidates = store.search(
            row["query"],
            top_k=20
        )

        retrieval_ms = (
            time.perf_counter() - start
        ) * 1000

        start = time.perf_counter()

        ranked = rerank(
            row["query"],
            candidates,
            top_n=4
        )

        reranking_ms = (
            time.perf_counter() - start
        ) * 1000

        retrieved_ids = [
            r["document_id"] for r in ranked
        ]

        expected = set(
            row["expected_document_ids"]
        )

        top1 = ranked[0]["reranker_score"]
        top2 = ranked[1]["reranker_score"]

        result = {
            "question_id": row["question_id"],
            "query": row["query"],
            "answerable": row["answerable"],
            "annotation_status": row["annotation_status"],
            "expected_document_ids": sorted(expected),
            "bi_encoder_top1": candidates[0]["bi_encoder_score"],
            "reranker_top1": top1,
            "reranker_top2": top2,
            "score_margin": top1 - top2,
            "retrieved_document_ids": retrieved_ids,
            "retrieved_chunk_ids": [
                r["chunk_id"] for r in ranked
            ],
            "hit_at_4": (
                bool(expected & set(retrieved_ids))
                if row["answerable"] else None
            ),
            "retrieval_ms": retrieval_ms,
            "reranking_ms": reranking_ms,
            "latency_ms": retrieval_ms + reranking_ms
        }

        results.append(result)

        print(
            row["question_id"],
            "|",
            "POSITIVE" if row["answerable"] else "NEGATIVE",
            "| CE:", round(top1, 4),
            "| Margin:", round(top1 - top2, 4),
            "| Hit:", result["hit_at_4"],
            "| ms:", round(result["latency_ms"], 2)
        )

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT.write_text(
        "\n".join(
            json.dumps(
                r,
                ensure_ascii=False,
                allow_nan=False
            )
            for r in results
        ) + "\n",
        encoding="utf-8"
    )

    assert len(results) == 40

    print("\nResults saved:", OUTPUT)
    print("Measured questions:", len(results))
    print("CALIBRATION SCORE PROFILING COMPLETED")


if __name__ == "__main__":
    main()
