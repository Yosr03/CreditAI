
import argparse
import hashlib
import json
import re
import time
import unicodedata

from pathlib import Path
from statistics import mean

from rag.vector_store import VectorStore
from rag.domain_enrichment import build_enriched_chunks
from rag.reranker import rerank, get_reranking_model
from rag.embeddings import get_embedding_model
from rag.composite_retrieval import composite_search
from rag.query_decomposition import decompose_query
from rag.evaluate_gold import metrics
from rag.pipeline import search_documents


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/rag"

SOURCE = FIXTURES / "retrieval_holdout.jsonl"
OUTPUT = ROOT / "data/processed/holdout_evaluation.json"

DEVELOPMENT_FILES = [
    FIXTURES / "retrieval_gold.jsonl",
    FIXTURES / "retrieval_gold_v2.jsonl",
    FIXTURES / "retrieval_calibration.jsonl",
]

CONFIGURATIONS = ("V1", "V2", "V3")

METRICS = (
    "recall",
    "precision",
    "mrr",
    "hit",
    "hit_at_1",
    "evidence_coverage",
)


def read_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
    ]


def normalize_query(query):
    text = unicodedata.normalize(
        "NFKD", query.casefold()
    )
    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )
    return re.sub(r"\W+", " ", text).strip()


def validate_holdout(rows, development_rows):

    if len(rows) != 20:
        raise ValueError(
            "Exactly 20 independent questions required"
        )

    known_queries = {
        normalize_query(row["query"])
        for row in development_rows
    }

    seen_queries = set()
    seen_ids = set()

    required = {
        "question_id",
        "category",
        "query",
        "exact_reference",
        "expected_status",
        "expected_document_ids",
        "expected_facts",
        "evidence_groups",
    }

    for row in rows:

        missing = required - set(row)

        if missing:
            raise ValueError(
                f"Missing fields: {missing}"
            )

        qid = row["question_id"]
        query = normalize_query(row["query"])

        if not qid or not query:
            raise ValueError("Empty question ID or query")

        if qid in seen_ids:
            raise ValueError(f"Duplicate ID: {qid}")

        if query in known_queries:
            raise ValueError(
                f"Development overlap: {qid}"
            )

        if query in seen_queries:
            raise ValueError(
                f"Duplicate holdout query: {qid}"
            )

        seen_ids.add(qid)
        seen_queries.add(query)

        status = row["expected_status"]
        expected = row["expected_document_ids"]
        groups = row["evidence_groups"]

        if status not in {
            "ok", "not_found",
            "needs_clarification"
        }:
            raise ValueError(
                f"Invalid status: {qid}"
            )

        if status == "ok":

            if not expected or not groups:
                raise ValueError(
                    f"Missing evidence: {qid}"
                )

            if not row["expected_facts"]:
                raise ValueError(
                    f"Missing expected facts: {qid}"
                )

            for group in groups:
                if not group or not set(group) <= set(expected):
                    raise ValueError(
                        f"Invalid evidence group: {qid}"
                    )

        elif expected or groups:
            raise ValueError(
                f"Unexpected evidence: {qid}"
            )

    return True


def retrieve(version, query, baseline, enriched):

    if version == "V1":
        return rerank(
            query,
            baseline.search(query, top_k=20),
            top_n=4,
        )

    if version == "V2":
        return rerank(
            query,
            enriched.search(query, top_k=10),
            top_n=4,
        )

    if version == "V3":
        return composite_search(
            enriched,
            query,
            top_k=10,
            top_n=4,
        )

    raise ValueError(f"Unknown version: {version}")


def serialize_passages(ranked):

    return [
        {
            "chunk_id": item["chunk_id"],
            "document_id": item["document_id"],
            "source_id": item.get("source_id"),
            "text": item["text"],
            "reranker_score": (
                float(item["reranker_score"])
                if item.get("reranker_score") is not None
                else None
            ),
        }
        for item in ranked
    ]


def evaluate_semantic(
    row, version, baseline, enriched
):

    start = time.perf_counter()

    ranked = retrieve(
        version,
        row["query"],
        baseline,
        enriched,
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    result = {
        "question_id": row["question_id"],
        "category": row["category"],
        "query": row["query"],
        "configuration": version,
        "expected_status": row["expected_status"],
        "expected_facts": row["expected_facts"],
        "expected_document_ids": (
            row["expected_document_ids"]
        ),
        "latency_ms": elapsed,
        "passages": serialize_passages(ranked),
        "subqueries": (
            decompose_query(row["query"])
            if version == "V3"
            else []
        ),
        "human_evidence_review": "pending",
    }

    if row["expected_status"] == "ok":

        result["metrics"] = metrics(
            ranked,
            set(row["expected_document_ids"]),
            row["evidence_groups"],
        )

    else:
        result["metrics"] = None
        result["answerability_verified"] = False

    return result


def evaluate_exact(row):

    start = time.perf_counter()

    response = search_documents(
        query=row["query"],
        exact_reference=row["exact_reference"],
    )

    passages = (
        response.get("data") or {}
    ).get("passages", [])

    ids = {
        item["document_id"]
        for item in passages
    }

    groups = row["evidence_groups"]

    coverage_ok = all(
        bool(set(group) & ids)
        for group in groups
    )

    return {
        "question_id": row["question_id"],
        "query": row["query"],
        "exact_reference": row["exact_reference"],
        "expected_status": row["expected_status"],
        "actual_status": response["status"],
        "exact_correct": (
            response["status"] == row["expected_status"]
            and coverage_ok
        ),
        "passages": passages,
        "latency_ms": (
            time.perf_counter() - start
        ) * 1000,
        "human_evidence_review": "pending",
    }


def summarize(results):

    summary = {}

    for version in CONFIGURATIONS:

        rows = [
            row for row in results
            if row["configuration"] == version
        ]

        positives = [
            row for row in rows
            if row["metrics"] is not None
        ]

        summary[version] = {
            "semantic_questions": len(rows),
            "positive_questions": len(positives),
            "negative_questions": (
                len(rows) - len(positives)
            ),
            "latency_ms": (
                mean(r["latency_ms"] for r in rows)
                if rows else None
            ),
        }

        for metric in METRICS:

            values = [
                r["metrics"][metric]
                for r in positives
                if r["metrics"][metric] is not None
            ]

            summary[version][metric] = (
                mean(values) if values else None
            )

    return summary


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--validate-only",
        action="store_true",
    )

    args = parser.parse_args()

    if not SOURCE.exists():
        raise SystemExit(
            f"HOLDOUT NOT AVAILABLE: {SOURCE}"
        )

    rows = read_jsonl(SOURCE)

    development_rows = []

    for path in DEVELOPMENT_FILES:
        development_rows.extend(read_jsonl(path))

    validate_holdout(rows, development_rows)

    print("HOLDOUT VALIDATION: OK")
    print("Questions:", len(rows))
    print("Exact normalized duplicates: 0")

    if args.validate_only:
        return

    get_embedding_model()
    get_reranking_model()

    baseline = VectorStore.load()

    enriched = VectorStore.build(
        build_enriched_chunks()
    )

    known_ids = {
        item["document_id"]
        for item in baseline.chunks
    }

    for row in rows:
        unknown = (
            set(row["expected_document_ids"])
            - known_ids
        )

        if unknown:
            raise ValueError(
                f"Unknown documents: {unknown}"
            )

    semantic_results = []
    exact_results = []

    for index, row in enumerate(rows):

        if row["exact_reference"] is not None:

            exact_results.append(
                evaluate_exact(row)
            )

            continue

        # Rotate execution order to reduce order bias.
        offset = index % len(CONFIGURATIONS)

        order = (
            CONFIGURATIONS[offset:]
            + CONFIGURATIONS[:offset]
        )

        for version in order:

            result = evaluate_semantic(
                row,
                version,
                baseline,
                enriched,
            )

            semantic_results.append(result)

            print(
                row["question_id"],
                version,
                round(result["latency_ms"], 2),
                "ms",
            )

    report = {
        "dataset_sha256": hashlib.sha256(
            SOURCE.read_bytes()
        ).hexdigest(),
        "question_count": len(rows),
        "configurations": {
            "V1": {
                "enrichment": False,
                "top_k": 20,
                "top_n": 4,
            },
            "V2": {
                "enrichment": True,
                "top_k": 10,
                "top_n": 4,
            },
            "V3": {
                "enrichment": True,
                "decomposition": True,
                "top_k": 10,
                "top_n": 4,
            },
        },
        "summary": summarize(semantic_results),
        "exact_reference_accuracy": (
            mean(
                r["exact_correct"]
                for r in exact_results
            )
            if exact_results else None
        ),
        "semantic_results": semantic_results,
        "exact_results": exact_results,
        "human_review": "pending",
    }

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print(json.dumps(report["summary"], indent=2))
    print("RESULTS SAVED:", OUTPUT)


if __name__ == "__main__":
    main()
