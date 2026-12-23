# CreditAI - Documentary Retrieval V1

## Environment

Python 3.11.9

Validated retrieval dependencies:

- faiss-cpu==1.13.2
- sentence-transformers==6.3.0
- numpy==2.4.6
- torch==2.16.0
- transformers==5.27.1
- beautifulsoup4==4.15.0
- pymupdf==2.3

## Rebuild the documentary corpus

python data/prepare_corpus.py

## Build the FAISS index

python -m rag.build_index

## Public interface

from rag.pipeline import search_documents

result = search_documents(
    query="Quelle est la duree maximale du Credit Direct ?",
    exact_reference=None
)

## Direct smoke test

python -c "from rag.pipeline import search_documents; print(search_documents('Duree maximale du Credit Direct'))"

## Real Document Tool integration

python -c "from tools.document_tool import search_credit_documents; print(search_credit_documents(query='Duree maximale du Credit Direct'))"

## Integration tests

python -m unittest tests.test_rag_pipeline -v

## Retrieval configuration

- 29 documentary sections
- 32 chunks
- Target chunk size: 500 characters
- Target overlap: 100 characters
- Financial tables preserved
- Bi-encoder: intfloat/multilingual-e5-small
- Embedding dimension: 384
- FAISS IndexFlatIP
- Retrieval Top K: 20
- CrossEncoder: cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
- Reranking Top N: 4
- CPU execution
- Exact reference lookup
- Source metadata and index integrity checks

## Local artifacts

Raw documents, generated corpus and FAISS index are
not committed to the public repository.

The index is loaded automatically when available.
If missing, it is built from the prepared corpus.

Rebuild the index after changing the corpus.

## Current limitations

This is an integration-ready V1, not the final evaluated RAG.

The status ok means documentary candidates were retrieved.
It does not guarantee that the question is answerable.

Semantic abstention calibration remains pending.
The agent must verify evidence before generating an answer.

CrossEncoder scores are raw scores, not probabilities.

Model revisions are not yet pinned.
LangChain retrieval integration remains pending.

Reuse of the first NLP deliverable is not confirmed.
The current models are provisional.

Remote corpus reconstruction must be verified on another PC.

Full retrieval evaluation on the Golden Dataset is pending.
