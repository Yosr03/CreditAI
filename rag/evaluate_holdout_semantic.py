import json
import time
from pathlib import Path
from statistics import mean

from rag.vector_store import VectorStore
from rag.reranker import rerank
from rag.pipeline import search_documents
from rag.embeddings import get_embedding_model
from rag.reranker import get_reranking_model

ROOT = Path(__file__).resolve().parents[1]

SOURCE = (
    ROOT / "tests" / "fixtures" / "rag"
    / "retrieval_holdout_semantic.jsonl"
)

OUTPUT = (
    ROOT / "data" / "processed"
    / "holdout_semantic_evaluation.jsonl"
)


def confidence(score, margin):

    if score >= -2 and margin >= 1:
        return "high"

    if score >= -2 and margin >= 0.4:
        return "medium"

    return "low"


def metrics(ranked, expected, groups):

    ids = [
        item["document_id"]
        for item in ranked
    ]

    relevant = set(ids) & expected

    reciprocal_rank = next(
        (
            1 / rank
            for rank, doc_id in enumerate(ids, 1)
            if doc_id in expected
        ),
        0.0
    )

    coverage = (
        sum(
            bool(set(group) & set(ids))
            for group in groups
        ) / len(groups)
        if groups else None
    )

    return {
        "recall": len(relevant) / len(expected),
        "precision": (
            sum(doc_id in expected for doc_id in ids)
            / len(ids)
            if ids else 0.0
        ),
        "mrr": reciprocal_rank,
        "hit": bool(relevant),
        "hit_at_1": bool(ids and ids[0] in expected),
        "evidence_coverage": coverage
    }


def main():

    rows = [
        json.loads(line)
        for line in SOURCE.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
    ]

    store = VectorStore.load()

    get_embedding_model()
    get_reranking_model()

    results = []

    for row in rows:

        start = time.perf_counter()

        expected = set(
            row["expected_document_ids"]
        )

        groups = row["evidence_groups"]

        result = {
            "question_id": row["question_id"],
            "category": row["category"],
            "expected_status": row["expected_status"],
            "query": row["query"]
        }

        if row["exact_reference"] is not None:

            response = search_documents(
                query=row["query"],
                exact_reference=row["exact_reference"]
            )

            passages = response["data"].get(
                "passages", []
            )

            ids = [
                p["document_id"]
                for p in passages
            ]

            result.update({
                "mode": "exact_reference",
                "actual_status": response["status"],
                "retrieved_document_ids": ids,
                "exact_correct": (
                    response["status"]
                    == row["expected_status"]
                    and (
                        not expected
                        or bool(expected & set(ids))
                    )
                )
            })

        else:

            candidates = store.search(
                row["query"],
                top_k=20
            )

            ranked = rerank(
                row["query"],
                candidates,
                top_n=4
            )

            score = ranked[0]["reranker_score"]

            margin = (
                score
                - ranked[1]["reranker_score"]
            )

            level = confidence(score, margin)

            result.update({
                "mode": "semantic",
                "score": score,
                "margin": margin,
                "confidence": level,
                "retrieved_document_ids": [
                    p["document_id"] for p in ranked
                ],
                "strict_accept": level == "high",
                "permissive_accept": level != "low"
            })

            if expected:

                result["faiss_at_20"] = metrics(
                    candidates,
                    expected,
                    groups
                )

                result["faiss_at_4"] = metrics(
                    candidates[:4],
                    expected,
                    groups
                )

                result["reranker_at_4"] = metrics(
                    ranked,
                    expected,
                    groups
                )

        result["latency_ms"] = (
            time.perf_counter() - start
        ) * 1000

        results.append(result)

        print(
            row["question_id"],
            "|",
            result["mode"],
            "|",
            result.get(
                "confidence",
                result.get("actual_status")
            ),
            "|",
            round(result["latency_ms"], 2),
            "ms"
        )

    positives = [
        r for r in results
        if "reranker_at_4" in r
    ]

    print("\nRETRIEVAL METRICS")

    for stage in [
        "faiss_at_20",
        "faiss_at_4",
        "reranker_at_4"
    ]:

        print("\n", stage)

        for metric in [
            "recall",
            "precision",
            "mrr",
            "hit",
            "hit_at_1",
            "evidence_coverage"
        ]:

            print(
                metric,
                ":",
                round(
                    mean(
                        r[stage][metric]
                        for r in positives
                    ),
                    4
                )
            )

    semantic = [
        r for r in results
        if r["mode"] == "semantic"
    ]

    print("\nCONFIDENCE FILTER EVALUATION")

    for strategy in [
        "strict_accept",
        "permissive_accept"
    ]:

        tp = tn = fp = fn = 0

        for r in semantic:

            actual = r["expected_status"] == "ok"
            accepted = r[strategy]

            if actual and accepted:
                tp += 1
            elif not actual and not accepted:
                tn += 1
            elif not actual and accepted:
                fp += 1
            else:
                fn += 1

        print(strategy, {
            "tp": tp,
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "accuracy": (tp + tn) / len(semantic)
        })

    exact = [
        r for r in results
        if r["mode"] == "exact_reference"
    ]

    if exact:
        print(
            "\nEXACT REFERENCE ACCURACY:",
            mean(r["exact_correct"] for r in exact)
        )
    else:
        print(
            "\nEXACT REFERENCE ACCURACY: N/A "
            "(aucune question exact_reference dans ce benchmark)"
        )

    print(
        "AVERAGE SEMANTIC LATENCY:",
        round(
            mean(r["latency_ms"] for r in semantic),
            2
        ),
        "ms"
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

    print("\nResults saved:", OUTPUT)
    print("GOLD EVALUATION COMPLETED")


if __name__ == "__main__":
    main()
