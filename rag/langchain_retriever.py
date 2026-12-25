from typing import Any

from pydantic import ConfigDict, Field

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_core.callbacks import CallbackManagerForRetrieverRun

from rag.runtime import get_vector_store
from rag.reranker import rerank


class CreditDocumentRetriever(BaseRetriever):

    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )

    vector_store: Any

    top_k: int = Field(default=20, gt=0)
    top_n: int = Field(default=4, gt=0)

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:

        if not isinstance(query, str) or not query.strip():
            raise ValueError("A non-empty query is required")

        if self.top_n > self.top_k:
            raise ValueError("top_n must not exceed top_k")

        query = query.strip()

        candidates = self.vector_store.search(
            query,
            top_k=self.top_k
        )

        ranked = rerank(
            query,
            candidates,
            top_n=self.top_n
        )

        documents = []

        for record in ranked:

            metadata = {
                key: value
                for key, value in record.items()
                if key not in ("text", "embedding_text")
            }

            document = Document(
                page_content=record["text"],
                metadata=metadata
            )

            documents.append(document)

        return documents


def build_langchain_retriever(
    top_k: int | None = None,
    top_n: int = 4,
    *,
    variant: str = "v1"
) -> CreditDocumentRetriever:

    if variant not in ("v1", "v2"):
        raise ValueError(
            f"Unsupported retrieval variant: {variant}"
        )

    if top_k is None:
        top_k = 20 if variant == "v1" else 10

    return CreditDocumentRetriever(
        vector_store=get_vector_store(variant),
        top_k=top_k,
        top_n=top_n
    )
