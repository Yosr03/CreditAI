import json
import time
from pathlib import Path
from statistics import mean

from rag.vector_store import VectorStore
from rag.reranker import rerank, get_reranking_model
from rag.embeddings import get_embedding_model
from rag.evaluate_gold import metrics

SOURCE = Path(
    "tests/fixtures/rag/retrieval_gold_v2.jsonl"
)

rows = [
    json.loads(line)
    for line in SOURCE.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

rows = [
    row for row in rows
    if row["expected_status"] == "ok"
    and row["exact_reference"] is None
]

store = VectorStore.load()

get_embedding_model()
get_reranking_model()

results = []

for k in [10, 20, 25, 32]:

    measurements = []

    print("\n=== FAISS TOP", k, "===")

    for row in rows:

        start = time.perf_counter()

        candidates = store.search(
            row["query"],
            top_k=k
        )

        ranked = rerank(
            row["query"],
            candidates,
            top_n=4
        )

        elapsed = (
            time.perf_counter() - start
        ) * 1000

        expected = set(
            row["expected_document_ids"]
        )

        groups = row["evidence_groups"]

        retrieval = metrics(
            candidates,
            expected,
            groups
        )

        final = metrics(
            ranked,
            expected,
            groups
        )

        measurements.append({
            "question_id": row["question_id"],
            "candidate_hit": retrieval["hit"],
            "candidate_recall": retrieval["recall"],
            "final": final,
            "latency_ms": elapsed,
            "retrieved_document_ids": [
                r["document_id"] for r in ranked
            ]
        })

        if not final["hit"]:
            print("MISS:", row["question_id"])

        elif final["evidence_coverage"] < 1:
            print(
                "PARTIAL:",
                row["question_id"],
                final["evidence_coverage"]
            )

    summary = {
        "top_k": k,
        "top_n": 4,
        "questions": len(measurements),
        "candidate_hit": mean(
            r["candidate_hit"]
            for r in measurements
        ),
        "candidate_recall": mean(
            r["candidate_recall"]
            for r in measurements
        ),
        "latency_ms": mean(
            r["latency_ms"]
            for r in measurements
        )
    }

    for metric in [
        "recall",
        "precision",
        "mrr",
        "hit",
        "hit_at_1",
        "evidence_coverage"
    ]:

        summary[metric] = mean(
            r["final"][metric]
            for r in measurements
        )

    print(json.dumps(summary, indent=2))

    results.append({
        "summary": summary,
        "details": measurements
    })

output = Path(
    "data/processed/top_k_experiment.json"
)

output.write_text(
    json.dumps(
        results,
        indent=2,
        ensure_ascii=False,
        allow_nan=False
    ),
    encoding="utf-8"
)

print("\nResults saved:", output)
print("TOP K EXPERIMENT COMPLETED")
