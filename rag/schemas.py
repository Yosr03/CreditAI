import math

VALID_STATUSES = {
    "ok",
    "not_found",
    "invalid_input",
    "needs_clarification",
    "error",
}


def build_response(
    status: str,
    data: dict | None = None,
    sources: list | None = None,
    message: str = ""
) -> dict:

    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {status}")

    return {
        "status": status,
        "data": data if data is not None else {},
        "sources": sources if sources is not None else [],
        "message": message
    }


def build_source(record: dict) -> dict:

    return {
        "source_id": record["source_id"],
        "source_type": "document",
        "title": record["title"],
        "reference": record["reference"],
        "page": record["page"],
        "url": record["url"],
        "is_synthetic": record["is_synthetic"]
    }


def build_passage(record: dict, score: float) -> dict:

    if isinstance(score, bool):
        raise ValueError("Invalid retrieval score")

    score = float(score)

    if not math.isfinite(score):
        raise ValueError("Invalid retrieval score")

    return {
        "chunk_id": record.get(
            "chunk_id", record["document_id"]
        ),
        "document_id": record["document_id"],
        "source_id": record["source_id"],
        "text": record["text"],
        "score": score
    }
