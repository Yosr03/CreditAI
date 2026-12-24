# CreditAI - P1 Final Technical Delivery

## 1. Delivery scope

- Data engineering and documentary corpus.
- Structured financial datasets.
- Dense retrieval and cross-encoder reranking.
- LangChain retrieval integration.
- Comparative retrieval evaluation.
- Index persistence and integrity validation.

## 2. Selected operational configuration

V2 is the recommended operational retrieval configuration.

- Embedding model: intfloat/multilingual-e5-small.
- Embedding dimension: 384.
- FAISS IndexFlatIP with normalized embeddings.
- Domain vocabulary enrichment of embedding_text.
- Cross-encoder: cross-encoder/mmarco-mMiniLMv2-L12-H384-v1.
- FAISS top_k: 10.
- Reranking top_n: 4.
- Original documentary texts and metadata preserved.
- Exact-reference retrieval unchanged.

V1 remains available as the baseline.
V3 remains available for experimental composite retrieval.

## 3. Holdout benchmark

The holdout contains 20 semantic questions:
16 answerable and 4 unanswerable.

Quality metrics below concern answerable questions.
Latency concerns all 20 semantic questions.

| Metric | V1 | V2 | V3 |
|---|---:|---:|---:|
| Recall@4 | 0.828125 | 0.828125 | 0.859375 |
| Precision@4 | 0.296875 | 0.296875 | 0.312500 |
| MRR | 0.828125 | 0.828125 | 0.833333 |
| Hit@4 | 1.000000 | 1.000000 | 1.000000 |
| Evidence coverage | 0.828125 | 0.828125 | 0.859375 |
| Mean latency (ms) | 967.31 | 490.04 | 631.25 |

V2 reduces observed mean latency by 49.34% compared with V1,
while preserving the observed retrieval quality metrics.

V3 shows a small observed improvement in evidence coverage.
The paired bootstrap interval for the recall improvement
over V2 includes zero: [0, 0.09375].

Statistical superiority of V3 is therefore not established.

## 4. Operational architecture

Semantic query:
search_documents -> LangChain retriever -> V2 FAISS index
-> top 10 candidates -> cross-encoder -> top 4 passages.

Exact reference:
search_documents -> exact documentary matching
-> candidate chunking -> cross-encoder -> ranked passages.

The public response contract remains unchanged:
status, data, sources, message.

The retrieval layer does not certify answer availability.

## 5. Persistence and reconstruction

V1 index directory: data/processed/faiss/
V2 index directory: data/processed/faiss_v2/

Each index contains:
- index.faiss
- chunks.json
- manifest.json

Both indexes contain 32 vectors of dimension 384.

V2 enriches the embedding text of 15 out of 32 chunks.
Original documentary texts remain unchanged.

Missing indexes can be reconstructed automatically.
Incomplete, corrupted or incompatible indexes are rejected.

## 6. Technical validation

Executed on 2026-12-24:

| Validation | Result |
|---|---|
| LangChain V2 equivalence | 5/5 PASS |
| Operational V2 vs saved holdout benchmark | 20/20 PASS |
| LangChain unit and integration tests | 12/12 PASS |
| Runtime and integrity tests | 8/8 PASS |
| Complete regression suite | 258/258 PASS |
| Regression execution time | 30.141 seconds |
| Python dependency consistency | PASS |
| Holdout SHA256 integrity | PASS |
| Git diff whitespace validation | PASS |

The operational equivalence checks compare ranked chunk IDs,
source IDs, original text and reranking scores within tolerance.

These checks do not measure final agent answer correctness.

## 7. Reproducibility

Use Python 3.11 and install rag/requirements.txt.

Prepare the documentary corpus:

    python -m data.prepare_corpus

Initialize the operational index:

    python -c "from rag.runtime import get_vector_store; get_vector_store('v2')"

Run regression tests:

    python -m unittest discover -s tests -v

Validate and evaluate the holdout:

    python -m rag.evaluate_holdout --validate-only
    python -m rag.evaluate_holdout
    python -m rag.analyze_holdout

## 8. Evaluation artifacts

- tests/fixtures/rag/retrieval_holdout.jsonl
- rag/results/holdout/holdout_analysis.json
- rag/results/holdout/holdout_annotation_corrections.json

Holdout SHA256:

3a377824612e1e65ff916b63f2f01bcb175d71a7e1d479ef6c25b664ded74ab8

## 9. Limitations and pending team validation

- Small holdout and exploratory statistical analysis.
- Semantic overlap with development questions remains a limitation.
- Independent human evidence review is pending.
- HOLD_026 annotation correction is documented.
- The holdout contains no exact-reference questions.
- Exact-reference evaluation was performed separately on Gold.
- Retrieval success does not guarantee answer correctness.
- Unanswerable queries require downstream evidence verification.
- Synthetic financial rates are not official BH Bank rates.
- Final agent-level evaluation remains a team responsibility.
- Integration into develop requires team approval.
- NLP TP2 retrospective validation is documented separately.

## 10. Delivery decision

V2 is implemented and locally validated on feature/rag-v2.

V1 is preserved for reproducibility.
V3 is preserved for experimentation.

The final merge and agent-level validation remain subject
to team review.
