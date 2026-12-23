import json
import time

from pathlib import Path
from statistics import mean

from rag.vector_store import VectorStore
from rag.domain_enrichment import build_enriched_chunks
from rag.reranker import rerank, get_reranking_model
from rag.composite_retrieval import composite_search
from rag.query_decomposition import decompose_query
from rag.evaluate_gold import metrics


rows = [
    json.loads(line)
    for line in Path(
        "tests/fixtures/rag/retrieval_gold_v2.jsonl"
    ).read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

rows = [
    row for row in rows
    if row["expected_status"] == "ok"
    and row["exact_reference"] is None
]

store = VectorStore.build(build_enriched_chunks())
get_reranking_model()

results = []

for row in rows:

    query = row["query"]

    start = time.perf_counter()

    baseline = rerank(
        query,
        store.search(query, top_k=10),
        top_n=4
    )

    baseline_ms = (
        time.perf_counter() - start
    ) * 1000

    start = time.perf_counter()

    improved = composite_search(
        store,
        query,
        top_k=10,
        top_n=4
    )

    improved_ms = (
        time.perf_counter() - start
    ) * 1000

    expected = set(row["expected_document_ids"])
    groups = row["evidence_groups"]

    before = metrics(baseline, expected, groups)
    after = metrics(improved, expected, groups)

    results.append({
        "question_id": row["question_id"],
        "subqueries": decompose_query(query),
        "baseline": before,
        "improved": after,
        "baseline_ms": baseline_ms,
        "improved_ms": improved_ms,
        "before_ids": [
            x["document_id"] for x in baseline
        ],
        "after_ids": [
            x["document_id"] for x in improved
        ]
    })

    if decompose_query(query):

        print("\nQUESTION:", row["question_id"])
        print(query)
        print("BEFORE:", results[-1]["before_ids"])
        print("AFTER :", results[-1]["after_ids"])
        print(
            "COVERAGE:",
            before["evidence_coverage"],
            "->",
            after["evidence_coverage"]
        )

print("\n=== GLOBAL COMPARISON ===")

for key in [
    "recall",
    "precision",
    "mrr",
    "hit",
    "evidence_coverage"
]:

    before = mean(
        r["baseline"][key] for r in results
    )

    after = mean(
        r["improved"][key] for r in results
    )

    print(f"{key}: {before:.4f} -> {after:.4f}")

print(
    "Baseline latency:",
    mean(r["baseline_ms"] for r in results)
)

print(
    "Improved latency:",
    mean(r["improved_ms"] for r in results)
)

output = Path(
    "data/processed/composite_experiment.json"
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

print("RESULTS SAVED:", output)
