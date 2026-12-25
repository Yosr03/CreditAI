# CreditAI - Documentary Retrieval

## 1. Objective

The retrieval layer provides traceable documentary evidence
for the CreditAI agent.

It retrieves and ranks relevant passages without generating
the final financial answer.

The current scope is BH Bank housing credit products.

## 2. Environment

Validated Python version: 3.11.9.

Dependencies are maintained in rag/requirements.txt:

- beautifulsoup4==4.15.0
- pymupdf==2.3
- faiss-cpu==1.13.2
- sentence-transformers==6.3.0
- numpy==2.4.6
- torch==2.16.0
- transformers==5.27.1
- langchain==1.7.1
- langchain-core==1.9.6
- truststore==0.10.5

LangChain retrieval integration is implemented on the
experimental feature/rag-v2 branch.

The stable integrated V1 uses native FAISS retrieval.

## 3. Documentary corpus

- Three official BH Bank source documents.
- Twenty-nine documentary sections.
- Thirty-two indexed chunks.
- Original documentary evidence preserved.
- Source metadata and document identifiers retained.
- Synthetic credit rates excluded from the corpus.

## 4. Retrieval architecture

### Chunking

- Target chunk size: 500 characters.
- Target overlap: 100 characters.
- Financial tables preserved as complete units.

### Dense retrieval

- Bi-encoder: intfloat/multilingual-e5-small.
- Embedding dimension: 384.
- Normalized embeddings.
- E5 query and passage prefixes.
- FAISS IndexFlatIP.
- CPU execution.

### Reranking

- Cross-encoder: cross-encoder/mmarco-mMiniLMv2-L12-H384-v1.
- Final selection: Top 4 passages.
- Raw cross-encoder scores are not probabilities.

### Exact reference retrieval

Exact references are processed separately from semantic search.

The system identifies matching documentary records,
builds their chunks and reranks the candidates.

Missing references return not_found.
References matching multiple sources return needs_clarification.

## 5. Frozen retrieval configurations

| Configuration | Domain enrichment | Decomposition | Top K | Top N |
|---|---|---|---:|---:|
| V1 | No | No | 20 | 4 |
| V2 | Yes | No | 10 | 4 |
| V3 | Yes | Yes | 10 | 4 |

All configurations use metadata-enriched documentary records.

V2 adds domain-specific vocabulary and synonyms to the
embedding context without modifying original evidence.

V3 adds rule-based query decomposition and targeted
retrieval for supported composite questions.

The stable V1 remains integrated into develop.

The experimental public pipeline uses LangChain with
V1 retrieval parameters.

V2 and V3 are not activated in the public pipeline.

All three configurations remain frozen pending independent
holdout evaluation.

## 6. Main components

| Module | Responsibility |
|---|---|
| corpus.py | Documentary corpus loading |
| chunking.py | Documentary segmentation |
| embeddings.py | Dense vector generation |
| vector_store.py | FAISS indexing and search |
| reranker.py | Cross-encoder ranking |
| references.py | Exact reference matching |
| runtime.py | Cached retrieval runtime |
| langchain_retriever.py | LangChain retrieval adapter |
| pipeline.py | Public retrieval interface |
| schemas.py | Response and source schemas |
| domain_enrichment.py | Domain vocabulary enrichment |
| query_decomposition.py | Composite query decomposition |
| composite_retrieval.py | Targeted evidence retrieval |
| evaluate_holdout.py | Independent benchmark execution |
| analyze_holdout.py | Statistical comparison |

## 7. Public interface

    from rag.pipeline import search_documents

    result = search_documents(
        query="Quelle est la duree maximale du Credit Direct ?",
        exact_reference=None
    )

The response contains:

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

The status ok confirms that candidates were retrieved.
It does not establish that the question is answerable.

The agent must verify the sufficiency of documentary evidence.

## 8. Development evaluation

Evaluation resources:

- Golden Dataset V2: 30 questions.
- Positive semantic evaluation: 21 questions.
- Calibration dataset: 40 questions.
- Confidence calibration configurations: 63.

### Retrieval quality

| Metric | FAISS Top 4 | V1 | V2 | V3 |
|---|---:|---:|---:|---:|
| Recall@4 | 0.6874 | 0.8502 | 0.8883 | 0.9042 |
| Precision@4 | 0.3690 | 0.4524 | 0.4643 | 0.4762 |
| MRR@4 | 0.7778 | 0.8810 | 0.9286 | 0.9286 |
| Hit@4 | 0.8571 | 0.9524 | 1.0000 | 1.0000 |
| Evidence coverage | 0.8095 | 0.9048 | 0.9524 | 1.0000 |

These results describe development experiments.
They do not establish independent generalization.

### Latency

Enrichment experiment:

- V1 K20: 769.36 ms.
- V2 K10: 395.43 ms.

Composite retrieval experiment:

- V2 K10: 407.11 ms.
- V3 K10: 489.03 ms.

These measurements exclude initial model loading.
Latency comparisons should be interpreted within each
experimental run.

### Composite retrieval improvements

RAG_017:

- V2 evidence coverage: 0.50.
- V3 evidence coverage: 1.00.
- Missing Credit Direct evidence recovered: SRC001-S01.

RAG_019:

- V2 evidence coverage: 0.50.
- V3 evidence coverage: 1.00.
- Missing complementary credit evidence recovered: SRC002-S12.

Evidence coverage is measured using annotated documentary
evidence groups. It does not guarantee complete factual
answer correctness.

## 9. Confidence calibration

Strict threshold configuration:

- Calibration accuracy: 97.5%.
- Golden Dataset accuracy: 66.67%.

The difference demonstrates limited generalization.

Confidence thresholds remain experimental and non-blocking.
No automatic semantic rejection is enabled.

The agent must distinguish missing documentary evidence
from missing user information.

## 10. Independent holdout evaluation

An independent dataset of 20 annotated questions is planned.

The evaluation scripts are implemented and tested.

Expected dataset:

    tests/fixtures/rag/retrieval_holdout.jsonl

Validation:

    python -m rag.evaluate_holdout --validate-only

Benchmark:

    python -m rag.evaluate_holdout

Statistical analysis:

    python -m rag.analyze_holdout

The evaluation compares the three frozen configurations.

It includes:

- Recall, precision and reciprocal rank.
- Evidence coverage.
- Exact reference evaluation.
- Retrieval latency.
- Paired bootstrap confidence intervals.
- Per-question comparison.
- Human review of evidence and no-answer cases.

The independent dataset and its results are still pending.

No final retrieval configuration has been selected.

## 11. NLP traceability

The Sahla TP2 exercise was completed retrospectively
on 2026-12-24 in a separate environment.

The CreditAI reranker was reused in the TP2 notebook
with its source SHA-256 verified.

Four aggregate metric comparisons passed.

This establishes component compatibility and actual
CreditAI-to-TP2 reuse.

It does not establish historical reuse of a previously
completed TP2 deliverable during CreditAI development.

See docs/nlp_reuse_traceability.md.

## 12. Installation and reconstruction

From the repository root:

    python -m pip install -r rag/requirements.txt
    python -m pip check
    python data/prepare_corpus.py
    python -m rag.build_index

Expected outputs:

- 29 documentary sections.
- 32 FAISS vectors of dimension 384.

Independent reconstruction has been validated on the
integration environment.

Raw documents, generated corpus files and local FAISS
indexes are not committed to the public repository.

## 13. Reproduce development experiments

    python -m rag.audit_gold
    python -m rag.build_calibration
    python -m rag.evaluate_gold
    python -m rag.profile_calibration
    python -m rag.analyze_calibration
    python -m rag.experiment_top_k
    python -m rag.experiment_enrichment
    python -m rag.experiment_composite

Recorded development results are available in rag/results/.

## 14. Integration and testing

Stable integrated V1:

- Validated with the Document Tool.
- Independently reconstructed.
- 291 integration-environment tests passed at the
  recorded integration checkpoint.

Experimental branch:

- 250 tests passed at the recorded experimental checkpoint.
- LangChain adapter implemented.
- Independent benchmark evaluator implemented.
- Statistical analysis implemented.

These are recorded test results, not a new execution.

## 15. Known limitations

- BH Bank housing credit scope only.
- HOME_DIRECT rate bands are synthetic.
- Published savings rate effective dates are unknown.
- SRC005 is a manual visual summary.
- Internal section identifiers are not official bank references.
- Model repository revisions are not pinned.
- Development experiments informed V2 and V3 design.
- Query decomposition supports limited predefined patterns.
- Raw reranker scores are not calibrated probabilities.
- Semantic retrieval does not guarantee answerability.
- Independent holdout validation remains pending.
- Retrieval evaluation is distinct from final agent evaluation.


## Final delivery update - 2026-12-24

V2 is now implemented as the operational semantic retrieval configuration on feature/rag-v2.

The complete regression suite passed 258/258 tests.

See [P1 final delivery](../docs/p1_final_delivery.md) for the latest benchmark, validation, architecture and limitations.
