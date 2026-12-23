from rag.corpus import load_corpus

CHUNK_SIZE = 500
CHUNK_OVERLAP = 100


def is_table_section(record: dict) -> bool:
    section = record.get("section", "").casefold()

    return (
        "phase epargne - regime" in section
        or "phase credit - regime" in section
    )


def split_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP
) -> list[str]:

    if chunk_size <= 0 or not 0 <= overlap < chunk_size:
        raise ValueError("Invalid chunking parameters")

    if not text.strip():
        return []

    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0

    while start < len(text):

        end = min(start + chunk_size, len(text))

        if end < len(text):
            boundary = max(
                text.rfind("\n", start, end),
                text.rfind(" ", start, end)
            )

            if boundary > start + chunk_size // 2:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        next_start = max(start + 1, end - overlap)

        while (
            next_start < end
            and not text[next_start - 1].isspace()
        ):
            next_start += 1

        start = next_start

    return chunks


def chunk_document(record: dict) -> list[dict]:

    text = record["text"]

    preserve = is_table_section(record)

    if preserve:
        parts = [text]
    else:
        parts = split_text(text)

    prefix, separator, suffix = (
        record["embedding_text"].rpartition(text)
    )

    if not separator or suffix:
        raise ValueError(
            f"Invalid embedding context: {record['document_id']}"
        )

    chunks = []

    for number, part in enumerate(parts, 1):

        chunk = dict(record)

        chunk["chunk_id"] = (
            f"{record['document_id']}-C{number:03d}"
        )

        chunk["chunk_number"] = number
        chunk["chunk_count"] = len(parts)
        chunk["text"] = part
        chunk["embedding_text"] = prefix + part

        chunk["chunking_strategy"] = (
            "table_preserved" if preserve
            else "section_preserved" if len(parts) == 1
            else "overlapping_text"
        )

        chunks.append(chunk)

    return chunks


def build_chunks(
    records: list[dict] | None = None
) -> list[dict]:

    if records is None:
        records = load_corpus()

    chunks = []

    for record in records:
        chunks.extend(chunk_document(record))

    ids = [chunk["chunk_id"] for chunk in chunks]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate chunk IDs")

    return chunks
