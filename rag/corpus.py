import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CORPUS_PATH = (
    ROOT / "data" / "curated" /
    "corpus_enriched.jsonl"
)

REQUIRED_FIELDS = {
    "document_id",
    "source_id",
    "source_type",
    "title",
    "reference",
    "page",
    "url",
    "is_synthetic",
    "product_ids",
    "text",
    "embedding_text"
}


def load_corpus(path: Path = CORPUS_PATH) -> list[dict]:

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Corpus unavailable: {path}. "
            "Run python data/prepare_corpus.py first."
        )

    records = []
    seen_ids = set()

    with path.open(encoding="utf-8-sig") as file:

        for line_number, line in enumerate(file, 1):

            if not line.strip():
                continue

            record = json.loads(line)

            if not isinstance(record, dict):
                raise ValueError(
                    f"Invalid record at line {line_number}"
                )

            missing = REQUIRED_FIELDS - record.keys()

            if missing:
                raise ValueError(
                    f"Missing fields at line "
                    f"{line_number}: {missing}"
                )

            for field in (
                "document_id",
                "source_id",
                "title",
                "reference",
                "url",
                "text",
                "embedding_text"
            ):

                value = record[field]

                if not isinstance(value, str) or not value.strip():
                    raise ValueError(
                        f"Invalid {field} at line {line_number}"
                    )

            doc_id = record["document_id"]

            if doc_id in seen_ids:
                raise ValueError(
                    f"Duplicate document: {doc_id}"
                )

            if record["source_type"] != "document":
                raise ValueError(
                    f"Invalid source type: {doc_id}"
                )

            if record["is_synthetic"] is not False:
                raise ValueError(
                    f"Synthetic document rejected: {doc_id}"
                )

            if record["text"] not in record["embedding_text"]:
                raise ValueError(
                    f"Original content missing: {doc_id}"
                )

            seen_ids.add(doc_id)
            records.append(record)

    if not records:
        raise ValueError("The corpus is empty")

    return records
