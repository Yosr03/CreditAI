import re
import unicodedata


def normalize_reference(value: str) -> str:

    if not isinstance(value, str):
        raise ValueError("Reference must be text.")

    value = unicodedata.normalize("NFKD", value)

    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    value = value.casefold()

    value = re.sub(r"[\W_]+", " ", value)

    return " ".join(value.split())


def find_exact_reference(
    records: list[dict],
    exact_reference: str
) -> list[dict]:

    target = normalize_reference(exact_reference)

    if not target:
        raise ValueError("Reference must not be empty.")

    matches = []

    for record in records:

        candidates = [
            record.get("document_id"),
            record.get("source_id"),
            record.get("title"),
            record.get("reference"),
            record.get("section")
        ]

        normalized = {
            normalize_reference(value)
            for value in candidates
            if isinstance(value, str) and value.strip()
        }

        if target in normalized:
            matches.append(record)

    return matches
