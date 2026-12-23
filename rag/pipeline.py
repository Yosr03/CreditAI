import logging
from functools import lru_cache

from rag.corpus import load_corpus
from rag.chunking import build_chunks
from rag.references import find_exact_reference
from rag.schemas import (
    build_response,
    build_source,
    build_passage
)

logger = logging.getLogger(__name__)

TOP_K = 20
TOP_N = 4


@lru_cache(maxsize=1)
def get_vector_store():

    from rag.vector_store import VectorStore

    try:
        return VectorStore.load()

    except FileNotFoundError:

        store = VectorStore.build()
        store.save()

        return store


def search_documents(
    query: str,
    exact_reference: str | None = None
) -> dict:

    if not isinstance(query, str) or not query.strip():

        return build_response(
            "invalid_input",
            message="A non-empty query is required."
        )

    if exact_reference is not None:

        if (
            not isinstance(exact_reference, str)
            or not exact_reference.strip()
        ):

            return build_response(
                "invalid_input",
                message="Invalid exact reference."
            )

    query = query.strip()

    try:

        if exact_reference is not None:

            records = load_corpus()

            matches = find_exact_reference(
                records,
                exact_reference.strip()
            )

            if not matches:

                return build_response(
                    "not_found",
                    message="Exact reference not found."
                )

            source_ids = {
                record["source_id"]
                for record in matches
            }

            if len(source_ids) > 1:

                return build_response(
                    "needs_clarification",
                    sources=[
                        build_source(record)
                        for record in matches
                    ],
                    message="Reference matches multiple sources."
                )

            candidates = build_chunks(matches)

            retrieval_mode = "exact_reference"

        else:

            store = get_vector_store()

            candidates = store.search(
                query,
                top_k=TOP_K
            )

            retrieval_mode = "semantic"

        if not candidates:

            return build_response(
                "not_found",
                message="No document candidates found."
            )

        from rag.reranker import rerank

        ranked = rerank(
            query,
            candidates,
            top_n=TOP_N
        )

        if not ranked:

            return build_response(
                "not_found",
                message="No ranked passages found."
            )

        passages = []
        sources = []
        seen_sources = set()

        for record in ranked:

            passage = build_passage(
                record,
                record["reranker_score"]
            )

            passages.append(passage)

            source = build_source(record)

            source_key = (
                source["source_id"],
                source["reference"],
                source["page"]
            )

            if source_key not in seen_sources:

                sources.append(source)
                seen_sources.add(source_key)

        return build_response(
            "ok",
            data={
                "passages": passages,
                "retrieval_mode": retrieval_mode,
                "score_type": "cross_encoder_raw",
                "answerability_verified": False
            },
            sources=sources,
            message=(
                "Document candidates retrieved. "
                "Answer availability must be verified "
                "against the passages."
            )
        )

    except Exception:

        logger.exception("Document retrieval failed")

        return build_response(
            "error",
            message="Document retrieval failed."
        )
