import json
from pathlib import Path

from rag.corpus import load_corpus

ROOT = Path(__file__).resolve().parents[1]

SOURCE = (
    ROOT / "tests" / "fixtures" / "rag"
    / "retrieval_gold.jsonl"
)

TARGET = SOURCE.with_name("retrieval_gold_v2.jsonl")


def main():

    rows = [
        json.loads(line)
        for line in SOURCE.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
    ]

    corpus_ids = {
        record["document_id"]
        for record in load_corpus()
    }

    for row in rows:

        qid = row["question_id"]

        if qid == "RAG_002":

            row["query"] = (
                "Quelle part maximale du revenu brut "
                "peut etre consacree au remboursement "
                "du Credit Direct ?"
            )

        if qid == "RAG_010":

            row["expected_facts"] = [
                "3,5% par an",
                "net d'impot",
                "condition de resiliation positive "
                "mentionnee dans les tableaux"
            ]

        if qid == "RAG_016":

            row["expected_document_ids"] = [
                "SRC002-S12"
            ]

        if qid == "RAG_019":

            row["expected_facts"] = [
                "credit normal a 5%",
                "credit complementaire a 5,75%",
                "duree maximale de 25 ans",
                "credit normal de 12500 a 134000 TND",
                "limite de 40% du revenu brut",
                "credit complementaire de 12500 a 97000 TND",
                "financement insuffisant apres credit "
                "et epargne capitalisee"
            ]

        ids = row["expected_document_ids"]

        row["evidence_groups"] = (
            [ids] if ids else []
        )

        if qid == "RAG_010":

            row["evidence_groups"] = [
                [
                    "SRC002-S07",
                    "SRC002-S08",
                    "SRC002-S09",
                    "SRC002-S10"
                ],
                [
                    "SRC002-S07",
                    "SRC002-S08",
                    "SRC002-S09"
                ]
            ]

        elif qid == "RAG_017":

            row["evidence_groups"] = [
                ["SRC001-S01"],
                [
                    "SRC002-S06",
                    "SRC002-S01",
                    "SRC002-S10",
                    "SRC002-S07",
                    "SRC002-S08",
                    "SRC002-S09"
                ]
            ]

        elif qid == "RAG_019":

            row["evidence_groups"] = [
                ["SRC002-S06"],
                ["SRC002-S12"]
            ]

        elif qid in {
            "RAG_018",
            "RAG_020",
            "RAG_021"
        }:

            row["evidence_groups"] = [
                [doc_id] for doc_id in ids
            ]

        row["annotation_version"] = "2.0"

        assert set(ids) <= corpus_ids

        for group in row["evidence_groups"]:

            assert group
            assert set(group) <= set(ids)

        if row["expected_status"] == "not_found":

            assert not ids
            assert not row["evidence_groups"]

        else:

            assert ids
            assert row["evidence_groups"]

    assert len(rows) == 30

    assert len({
        r["question_id"] for r in rows
    }) == 30

    TARGET.write_text(
        "\n".join(
            json.dumps(
                row,
                ensure_ascii=False
            )
            for row in rows
        ) + "\n",
        encoding="utf-8"
    )

    print("Original dataset preserved:", SOURCE)
    print("Audited dataset created:", TARGET)
    print("Questions:", len(rows))

    print(
        "Evidence groups:",
        sum(
            len(r["evidence_groups"])
            for r in rows
        )
    )

    print("\nUPDATED QUESTIONS")

    for row in rows:

        if row["question_id"] in {
            "RAG_002",
            "RAG_010",
            "RAG_016",
            "RAG_017",
            "RAG_019"
        }:

            print(json.dumps(
                row,
                ensure_ascii=False,
                indent=2
            ))

    print("\nALL GOLD DATASET STRUCTURAL CHECKS PASSED")


if __name__ == "__main__":
    main()

