import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
CURATED = BASE / "curated"

GROUPS = {
    "SRC001": [
        ("Capacite de remboursement et duree", [1]),
        ("Objets du financement", list(range(2, 7))),
        ("Autofinancement", [7]),
        ("Cumul des credits", list(range(8, 12))),
        ("Assurances", list(range(12, 20))),
        ("Garanties et domiciliation", [20, 21])
    ],

    "SRC002": [
        ("Presentation, taux et duree", list(range(1, 6))),
        ("Avantages familiaux", [6, 7, 8]),
        ("Phase epargne - Regime 4 ans", [11]),
        ("Phase epargne - Regime 5 ans", [12]),
        ("Phase epargne - Regime 6 ans", [13]),
        ("Conditions du credit normal", [14, 15, 16, 17]),
        ("Phase credit - Regime 4 ans", list(range(20, 27))),
        ("Phase credit - Regime 5 ans", list(range(27, 34))),
        ("Phase credit - Regime 6 ans", list(range(34, 41))),
        ("Fiscalite et duree", [41, 42]),
        ("Possibilite d'un credit anticipe", [43, 44]),
        ("Credit complementaire", [45]),
        ("Autres financements possibles", [46, 47]),
        ("Cumul des livrets", [51, 52, 53, 54]),
        ("Assurances", list(range(55, 63))),
        ("Garanties et domiciliation", [63, 64])
    ]
}

records = []

for source_id, groups in GROUPS.items():

    document = json.loads(
        (CURATED / f"{source_id}_clean.json")
        .read_text(encoding="utf-8")
    )

    blocks = document["blocks"]

    expected = {"SRC001": 22, "SRC002": 65}
    assert len(blocks) == expected[source_id]

    for number, (section, indices) in enumerate(groups, 1):

        content = "\n".join(
            blocks[i]["text"] for i in indices
        )

        records.append({
            "document_id": f"{source_id}-S{number:02d}",
            "source_id": source_id,
            "source_type": "document",
            "title": document["title"],
            "institution": document["institution"],
            "page": None,
            "section": section,
            "reference": section,
            "reference_type": "internal_section_label",
            "product_ids": document["product_ids"],
            "url": document["url"],
            "language": "fr",
            "is_synthetic": False,
            "extraction_method": "html_semantic_grouping",
            "original_block_indices": indices,
            "text": content
        })

    print(f"{source_id}: {len(groups)} sections")

pdf_records = json.loads(
    (CURATED / "SRC005.json")
    .read_text(encoding="utf-8")
)

for record in pdf_records:
    record["reference_type"] = "original_section_title"

records.extend(pdf_records)

print(f"SRC005: {len(pdf_records)} sections")

output = CURATED / "corpus.jsonl"

with output.open("w", encoding="utf-8") as f:

    for record in records:
        f.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

print(f"\nTotal sections: {len(records)}")
print(f"Output: {output}")
print("CORPUS BUILD COMPLETED")
