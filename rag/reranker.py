from functools import lru_cache

import numpy as np
from sentence_transformers import CrossEncoder

MODEL_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
DEVICE = "cpu"
TOP_N = 4
BATCH_SIZE = 16


@lru_cache(maxsize=1)
def get_reranking_model():

    return CrossEncoder(
        MODEL_NAME,
        device=DEVICE
    )


def rerank(
    query: str,
    candidates: list[dict],
    top_n: int = TOP_N
) -> list[dict]:

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Invalid query")

    if (
        isinstance(top_n, bool)
        or not isinstance(top_n, int)
        or top_n <= 0
    ):
        raise ValueError("Invalid top_n")

    if not candidates:
        return []

    pairs = []

    for candidate in candidates:

        text = candidate.get("embedding_text")

        if not isinstance(text, str) or not text.strip():
            raise ValueError("Invalid candidate text")

        pairs.append((query.strip(), text))

    model = get_reranking_model()

    scores = np.asarray(
        model.predict(
            pairs,
            batch_size=BATCH_SIZE,
            show_progress_bar=False
        )
    )

    if scores.shape != (len(candidates),):
        raise ValueError("Unexpected reranking score shape")

    if not np.isfinite(scores).all():
        raise ValueError("Invalid reranking scores")

    ranking = np.argsort(-scores, kind="stable")

    results = []

    for idx in ranking[:top_n]:

        result = dict(candidates[int(idx)])

        result["reranker_score"] = float(scores[idx])

        results.append(result)

    return results
