import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
CURATED = BASE / "curated"

for source_id in ["SRC001", "SRC002"]:

    path = CURATED / f"{source_id}_blocks.json"

    document = json.loads(
        path.read_text(encoding="utf-8")
    )

    blocks = document["blocks"]
    cleaned = []

    savings_tables = 0
    credit_tables = 0
    excluded_tables = 0
    removed_navigation = 0
    removed_duplicates = 0

    for i, block in enumerate(blocks):

        text = block["text"].strip()
        kind = block["type"]

        if text.startswith("Autres produits"):
            removed_navigation = len(blocks) - i
            break

        if (
            i == 0
            and kind == "li"
            and text == document["title"]
        ):
            removed_duplicates += 1
            continue

        if kind == "table":

            header = text.splitlines()[0]

            if "Epargne minimale mensuelle" in header:

                savings_tables += 1
                regime = savings_tables + 3

                block = {
                    **block,
                    "section": "Phase epargne",
                    "regime_years": regime,
                    "reference": f"Phase epargne - Regime {regime} ans",
                    "text": (
                        f"PEL Classique - Phase epargne - "
                        f"Regime {regime} ans\n{text}"
                    )
                }

            elif "Montant crédit normal" in header:

                credit_tables += 1
                regime = credit_tables + 3

                block = {
                    **block,
                    "section": "Phase credit",
                    "regime_years": regime,
                    "reference": f"Phase credit - Regime {regime} ans",
                    "text": (
                        f"PEL Classique - Phase credit - "
                        f"Regime {regime} ans\n{text}"
                    )
                }

            elif "Durée de Remboursement" in header:

                excluded_tables += 1
                continue

            else:
                raise ValueError(
                    f"Unknown table: {header}"
                )

        cleaned.append(block)

    if source_id == "SRC002":
        assert savings_tables == 3
        assert credit_tables == 3
        assert excluded_tables == 1

    result = {
        **document,
        "blocks": cleaned,
        "cleaning_method": "navigation_filter_and_table_context"
    }

    output = CURATED / f"{source_id}_clean.json"

    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"\nSource: {source_id}")
    print(f"Initial blocks: {len(blocks)}")
    print(f"Cleaned blocks: {len(cleaned)}")
    print(f"Removed duplicates: {removed_duplicates}")
    print(f"Removed navigation blocks: {removed_navigation}")
    print(f"Savings tables: {savings_tables}")
    print(f"Credit tables: {credit_tables}")
    print(f"Excluded tables: {excluded_tables}")
    print(f"Output: {output}")

print("\nCLEANING COMPLETED")
