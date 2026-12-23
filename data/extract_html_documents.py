import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

BASE = Path(__file__).resolve().parent
RAW = BASE / "raw" / "documents"
OUTPUT = BASE / "curated"

OUTPUT.mkdir(parents=True, exist_ok=True)

SOURCES = [
    {
        "source_id": "SRC001",
        "filename": "SRC001_credit_direct.html",
        "title": "Le Crédit Direct",
        "product_ids": ["HOME_DIRECT"],
        "url": "https://www.bhbank.tn/le-credit-direct"
    },
    {
        "source_id": "SRC002",
        "filename": "SRC002_epargne_logement_classique.html",
        "title": "Le Crédit d'Epargne Logement Classique",
        "product_ids": [
            "HOME_SAVINGS",
            "HOME_SAVINGS_COMPLEMENTARY"
        ],
        "url": "https://www.bhbank.tn/le-credit-depargne-logement-classique"
    }
]

def clean(text):
    return re.sub(r"\s+", " ", text).strip()

for source in SOURCES:

    path = RAW / source["filename"]

    soup = BeautifulSoup(
        path.read_bytes(),
        "html.parser"
    )

    for tag in soup.select(
        "script, style, noscript, header, footer, nav"
    ):
        tag.decompose()

    content = (
        soup.find("main")
        or soup.find("article")
        or soup.body
    )

    if content is None:
        raise ValueError(f"No content: {path}")

    blocks = []

    for tag in content.find_all([
        "h1", "h2", "h3", "h4",
        "h5", "h6", "p", "li", "table"
    ]):

        if tag.find_parent("table"):
            continue

        if tag.name == "table":

            rows = []

            for tr in tag.find_all("tr"):
                cells = [
                    clean(cell.get_text(" ", strip=True))
                    for cell in tr.find_all(["th", "td"])
                ]

                if cells:
                    rows.append(" | ".join(cells))

            if rows:
                blocks.append({
                    "type": "table",
                    "text": "\n".join(rows)
                })

        else:
            text = clean(tag.get_text(" ", strip=True))

            if text:
                blocks.append({
                    "type": tag.name,
                    "text": text
                })

    if not blocks:
        raise ValueError(f"No blocks extracted: {path}")

    result = {
        **source,
        "source_type": "document",
        "institution": "BH Bank",
        "page": None,
        "language": "fr",
        "is_synthetic": False,
        "extraction_method": "beautifulsoup_html",
        "blocks": blocks
    }

    destination = OUTPUT / (
        source["source_id"] + "_blocks.json"
    )

    destination.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"Source: {source['source_id']}")
    print(f"Blocks: {len(blocks)}")
    print(f"Tables: {sum(b['type'] == 'table' for b in blocks)}")
    print(f"Output: {destination}")
    print("-" * 50)

print("HTML EXTRACTION COMPLETED")
