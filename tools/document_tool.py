import json
import math

from tools.common import response


VALID_STATUSES = {
    "ok",
    "not_found",
    "invalid_input",
    "needs_clarification",
    "error",
}

SOURCE_FIELDS = {
    "source_id",
    "source_type",
    "title",
    "reference",
    "page",
    "url",
    "is_synthetic",
}


def _search_backend(
    query: str,
    exact_reference: str | None = None
) -> dict:
    """Call the production RAG pipeline owned by Person 1."""

    from rag.pipeline import search_documents

    return search_documents(
        query=query,
        exact_reference=exact_reference
    )


def _validate_result(result: dict) -> dict:
    """Validate the shared RAG response contract."""

    if not isinstance(result, dict):
        raise ValueError("Invalid RAG response.")

    required = {"status", "data", "sources", "message"}

    if not required.issubset(result):
        raise ValueError("Incomplete RAG response.")

    if result["status"] not in VALID_STATUSES:
        raise ValueError("Unknown RAG status.")

    if not isinstance(result["data"], dict):
        raise ValueError("Invalid RAG data.")

    if not isinstance(result["sources"], list):
        raise ValueError("Invalid RAG sources.")

    if not isinstance(result["message"], str):
        raise ValueError("Invalid RAG message.")

    source_ids = set()

    for source in result["sources"]:

        if not isinstance(source, dict):
            raise ValueError("Invalid source object.")

        if not SOURCE_FIELDS.issubset(source):
            raise ValueError("Incomplete source metadata.")

        for field in ("source_id", "title"):

            if (
                not isinstance(source[field], str)
                or not source[field].strip()
            ):
                raise ValueError("Invalid source metadata.")

        if source["source_type"] != "document":
            raise ValueError("Unexpected source type.")

        if not isinstance(source["is_synthetic"], bool):
            raise ValueError("Invalid synthetic flag.")

        source_ids.add(source["source_id"])

    if result["status"] == "ok":

        passages = result["data"].get("passages")

        if not isinstance(passages, list) or not passages:
            raise ValueError("Successful RAG result has no passages.")

        for passage in passages:

            if not isinstance(passage, dict):
                raise ValueError("Invalid passage.")

            fields = {"chunk_id", "source_id", "text", "score"}

            if not fields.issubset(passage):
                raise ValueError("Incomplete passage.")

            for field in ("chunk_id", "source_id", "text"):

                if (
                    not isinstance(passage[field], str)
                    or not passage[field].strip()
                ):
                    raise ValueError("Invalid passage field.")

            if passage["source_id"] not in source_ids:
                raise ValueError("Passage source is missing.")

            score = passage["score"]

            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
            ):
                raise ValueError("Invalid retrieval score.")

    json.dumps(result, allow_nan=False)

    return result


def search_credit_documents(
    query: str,
    exact_reference: str | None = None
) -> dict:
    """
    Retrieve documented housing credit information.

    Use for BH Bank housing credit conditions, eligibility,
    required documents, debt ratio rules, self-financing,
    savings credit conditions and exact documentary references.

    Use exact_reference when the user requests a specific
    document identifier, title or section reference.

    Do not use for synthetic HOME_DIRECT rate bands,
    numerical repayment calculations or structured savings
    plan lookup.

    Use the corresponding structured or calculation tools
    for those requests.

    Return retrieved passages and their sources.
    Do not invent missing documentary information.
    """

    if not isinstance(query, str) or not query.strip():

        return response(
            "invalid_input",
            message="A non-empty documentary query is required."
        )

    query = query.strip()

    if exact_reference is not None:

        if (
            not isinstance(exact_reference, str)
            or not exact_reference.strip()
        ):
            return response(
                "invalid_input",
                message="Exact reference must be non-empty text."
            )

        exact_reference = exact_reference.strip()

    try:

        result = _search_backend(
            query=query,
            exact_reference=exact_reference
        )

        return _validate_result(result)

    except ImportError:

        return response(
            "error",
            message="Document retrieval backend is unavailable."
        )

    except (ValueError, TypeError, KeyError, OverflowError):

        return response(
            "error",
            message="Invalid document retrieval response."
        )

    except Exception:

        return response(
            "error",
            message="Document retrieval failed."
        )
