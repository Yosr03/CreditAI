from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "intfloat/multilingual-e5-small"
EMBEDDING_DIMENSION = 384
DEVICE = "cpu"
BATCH_SIZE = 16


@lru_cache(maxsize=1)
def get_embedding_model():
    return SentenceTransformer(
        MODEL_NAME,
        device=DEVICE
    )


def validate_embeddings(
    embeddings: np.ndarray,
    expected_count: int
) -> np.ndarray:

    embeddings = np.ascontiguousarray(
        embeddings,
        dtype=np.float32
    )

    expected_shape = (
        expected_count,
        EMBEDDING_DIMENSION
    )

    if embeddings.shape != expected_shape:
        raise ValueError(
            f"Unexpected embedding shape: {embeddings.shape}"
        )

    if not np.isfinite(embeddings).all():
        raise ValueError("Non-finite embeddings")

    norms = np.linalg.norm(embeddings, axis=1)

    if not np.allclose(norms, 1.0, atol=1e-5):
        raise ValueError("Embeddings are not normalized")

    return embeddings


def encode_documents(chunks: list[dict]) -> np.ndarray:

    if not chunks:
        raise ValueError("No chunks to encode")

    texts = []

    for chunk in chunks:

        text = chunk.get("embedding_text")

        if not isinstance(text, str) or not text.strip():
            raise ValueError("Invalid document text")

        texts.append("passage: " + text)

    model = get_embedding_model()

    token_lengths = [
        len(model.tokenizer(
            text,
            truncation=False
        )["input_ids"])
        for text in texts
    ]

    if max(token_lengths) > model.max_seq_length:
        raise ValueError("Document exceeds model token limit")

    embeddings = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False
    )

    return validate_embeddings(
        embeddings,
        len(chunks)
    )


def encode_query(query: str) -> np.ndarray:

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Invalid query")

    model = get_embedding_model()

    text = "query: " + query.strip()

    tokens = model.tokenizer(
        text,
        truncation=False
    )["input_ids"]

    if len(tokens) > model.max_seq_length:
        raise ValueError("Query exceeds model token limit")

    embeddings = model.encode(
        [text],
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False
    )

    return validate_embeddings(embeddings, 1)
