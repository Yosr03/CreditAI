import logging
from rag.runtime import get_vector_store
from rag.langchain_retriever import build_langchain_retriever

from rag.corpus import load_corpus
from rag.chunking import build_chunks
from rag.references import find_exact_reference
from rag.schemas import (
    build_response,
    build_source,
    build_passage
)

logger = logging.getLogger(__name__)

RETRIEVAL_VARIANT = "v2"
TOP_K = 10
TOP_N = 4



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

        else:

            retriever = build_langchain_retriever(
                top_k=TOP_K,
                top_n=TOP_N,
                variant=RETRIEVAL_VARIANT
            )

            documents = retriever.invoke(query)

            ranked = [
                {
                    **doc.metadata,
                    "text": doc.page_content
                }
                for doc in documents
            ]

            retrieval_mode = "semantic"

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
