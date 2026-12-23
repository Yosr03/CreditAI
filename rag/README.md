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

This is an evaluated V1 ready for integration review.

The status ok means documentary candidates were retrieved.
It does not guarantee that the question is answerable.

Semantic confidence calibration has been evaluated. Confidence indicators remain experimental and non-blocking.
The agent must verify evidence before generating an answer.

CrossEncoder scores are raw scores, not probabilities.

Model revisions are not yet pinned.
LangChain retrieval integration remains pending.

Reuse of the first NLP deliverable is not confirmed.
The current models are provisional.

Remote corpus reconstruction must be verified on another PC.

Retrieval evaluation on the Golden Dataset has been completed.


## Installation

Use Python 3.11.

    python -m pip install -r rag/requirements.txt
    python -m pip check

## Complete reconstruction

Run from the repository root:

    python data/prepare_corpus.py
    python -m rag.build_index
    python data/extract_savings_plans.py
    python data/validate_credit_rates.py

Expected documentary corpus: 29 sections.
Expected FAISS index: 32 vectors, dimension 384.

## Evaluation datasets

- Golden Dataset V2: 30 questions.
- Semantic positive evaluation: 21 questions.
- Calibration dataset: 40 questions.
- Calibration configurations: 63.

## Experimental results

| Metric | FAISS Top 4 | V1 Reranking | Experimental V2 K10 |
|---|---:|---:|---:|
| Recall@4 | 0.6874 | 0.8502 | 0.8883 |
| Precision@4 | 0.3690 | 0.4524 | 0.4643 |
| MRR@4 | 0.7778 | 0.8810 | 0.9286 |
| Hit@4 | 0.8571 | 0.9524 | 1.0000 |
| Evidence coverage | 0.8095 | 0.9048 | 0.9524 |

V1 K20 mean latency: 769.36 ms.
Experimental V2 K10 mean latency: 395.43 ms.

These latency measurements exclude model loading.

V2 uses domain vocabulary enrichment without modifying
the original documentary evidence.

V2 remains experimental and is not enabled in the
public search_documents pipeline.

Two composite questions remain partially covered.
Independent holdout validation is still required.

## Reproduce experiments

    python -m rag.audit_gold
    python -m rag.build_calibration
    python -m rag.evaluate_gold
    python -m rag.profile_calibration
    python -m rag.analyze_calibration
    python -m rag.experiment_top_k
    python -m rag.experiment_enrichment

## Confidence policy

CrossEncoder scores are not probabilities.

Strict calibration accuracy: 97.5 percent.
Strict Golden Dataset accuracy: 66.67 percent.

Confidence indicators must remain non-blocking.
They are not yet exposed by the public pipeline.

The agent must distinguish missing user information
from missing documentary evidence.

## Public response contract

search_documents(query: str, exact_reference: str | None = None)

Always returns:

- status
- data
- sources
- message

Supported statuses:

- ok
- not_found
- invalid_input
- needs_clarification
- error

Successful data contains:

- passages
- retrieval_mode
- score_type
- answerability_verified

Each passage contains:

- chunk_id
- document_id
- source_id
- text
- score

Each source contains:

- source_id
- source_type
- title
- reference
- page
- url
- is_synthetic

The status ok confirms retrieval, not answerability.

## Integration limitations

- BH Bank is the reference institution for V1.
- Multi-bank extension is a future architectural objective.
- HOME_DIRECT rate bands are synthetic.
- Savings plan data comes from documentary sources.
- Model revisions are not pinned.
- First NLP deliverable reuse remains unresolved.
- LangChain retrieval integration remains pending.
- Fresh reconstruction on another PC remains unverified.
- Shared dependency compatibility requires integration testing.

