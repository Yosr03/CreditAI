import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
CURATED = BASE / "curated"

source = CURATED / "corpus.jsonl"
output = CURATED / "corpus_enriched.jsonl"

records = [
    json.loads(line)
    for line in source.read_text(
        encoding="utf-8"
    ).splitlines()
    if line.strip()
]

PRODUCT_LABELS = {
    "HOME_DIRECT": "Credit Direct",
    "HOME_SAVINGS": "Epargne Logement Classique",
    "HOME_SAVINGS_COMPLEMENTARY":
        "Credit complementaire du PEL Classique"
}

PRODUCT_CORRECTIONS = {
    "SRC002-S03": ["HOME_SAVINGS"],
    "SRC002-S04": ["HOME_SAVINGS"],
    "SRC002-S05": ["HOME_SAVINGS"],
    "SRC002-S06": ["HOME_SAVINGS"],
    "SRC002-S12": [
        "HOME_SAVINGS_COMPLEMENTARY"
    ]
}

CONTEXT = {
    "SRC002-S13": (
        "Autres financements proposes lorsque "
        "le credit et l'epargne capitalisee "
        "ne suffisent pas a financer "
        "le projet immobilier."
    )
}

for record in records:

    doc_id = record["document_id"]

    if doc_id in PRODUCT_CORRECTIONS:
        record["product_ids"] = (
            PRODUCT_CORRECTIONS[doc_id]
        )

    labels = [
        PRODUCT_LABELS[p]
        for p in record["product_ids"]
    ]

    context = [
        f"Institution : {record['institution']}",
        f"Document : {record['title']}",
        f"Produit : {', '.join(labels)}",
        f"Section : {record['section']}"
    ]

    if doc_id in CONTEXT:
        context.append(
            f"Contexte : {CONTEXT[doc_id]}"
        )

    if record["page"] is not None:
        context.append(
            f"Page : {record['page']}"
        )

    record["embedding_text"] = (
        "\n".join(context)
        + "\n\n"
        + record["text"]
    )

with output.open("w", encoding="utf-8") as f:
    for record in records:
        f.write(
            json.dumps(
                record,
                ensure_ascii=False
            ) + "\n"
        )

print(f"Sections enriched: {len(records)}")
print(f"Product metadata corrections: {len(PRODUCT_CORRECTIONS)}")
print(f"Additional contexts: {len(CONTEXT)}")
print(f"Output: {output}")
print("ENRICHMENT COMPLETED")
