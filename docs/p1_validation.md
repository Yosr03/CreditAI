# CreditAI - P1 Validation Report

## 1. Validation objective

This document consolidates the recorded validation
evidence for the P1 contribution.

It distinguishes:

- Data integrity validation.
- Structured dataset validation.
- Documentary corpus validation.
- Retrieval quality evaluation.
- Confidence calibration.
- Software testing.
- Independent reconstruction.
- Pending independent evaluation.

Recorded results are historical execution results,
not a new execution of the validation suite.

## 2. Source integrity validation

| Source | Validation | Result |
|---|---|---|
| SRC001 | HTML format and SHA-256 | PASS |
| SRC002 | HTML format and SHA-256 | PASS |
| SRC005 | PDF format and SHA-256 | PASS |

The download mechanism implements:

- Verified HTTPS.
- Certificate and hostname verification.
- SHA-256 integrity checks.
- File format verification.
- Controlled retry mechanism.
- Atomic file replacement.
- HTTPS-only redirects.

Sixteen automated tests were recorded for the
download and integrity mechanisms.

All three source integrity checks passed.

## 3. Structured financial dataset validation

### Savings plans

File: data/structured/savings_plans.csv

Number of records: 27.

| Validation | Result |
|---|---|
| Expected row count | PASS |
| Unique identifiers | PASS |
| Missing values | PASS |
| Financial consistency | PASS |
| Source metadata | PASS |
| Interest rate consistency | PASS |

The savings plans originate from SRC002.

### Synthetic credit rates

File: data/structured/credit_rates.csv

Number of records: 4.

The validation suite covers schema, identifiers,
missing values, numerical bounds, interval overlaps
and boundary cases.

Recorded result: 20/20 checks passed.

The rates remain synthetic academic assumptions.

## 4. Documentary corpus validation

| Indicator | Recorded result |
|---|---:|
| Official source documents | 3 |
| Credit Direct sections | 6 |
| Savings credit sections | 16 |
| Application form sections | 7 |
| Total documentary sections | 29 |
| Indexed chunks | 32 |
| Embedding dimensions | 384 |
| Modified evidence texts during enrichment | 0 |

The documentary corpus and structured financial
datasets remain separate.

The application form is represented by a manual
visual summary, not a verbatim PDF transcription.

### Corpus fingerprints

Base corpus SHA-256:

754c35a77c7d4a9591bea148ca65d44039d34f3877f287b32822024fbf92b64d

Metadata-enriched corpus SHA-256:

630dfeea6f5836581f07e8268d4b738c86ed988117c5ff0fe49a1f6da4f3382f

These fingerprints identify the recorded corpus snapshots.

## 5. Golden Dataset evaluation

The development Golden Dataset contains 30 questions:

- 21 positive semantic questions.
- 3 negative semantic questions.
- 6 exact reference questions.

The positive semantic questions are used to calculate
retrieval quality metrics.

Negative questions require separate answerability
and evidence sufficiency analysis.

Exact reference questions are evaluated separately.

## 6. Reranking validation

| Metric | FAISS Top 4 | V1 reranked Top 4 |
|---|---:|---:|
| Recall@4 | 0.6874 | 0.8502 |
| Precision@4 | 0.3690 | 0.4524 |
| MRR@4 | 0.7778 | 0.8810 |
| Hit@4 | 0.8571 | 0.9524 |
| Evidence coverage | 0.8095 | 0.9048 |

The cross-encoder improved the recorded development
retrieval metrics compared with dense retrieval alone.

Exact reference evaluation:

6/6 successful cases on the development dataset.

## 7. Candidate count experiment

| Candidate count | Approximate mean latency |
|---|---:|
| K = 10 | 379 ms |
| K = 20 | 766 ms |
| K = 25 | 1026 ms |
| K = 32 | 1269 ms |

The final retrieval metrics remained unchanged across
these candidate counts in the recorded experiment.

This supports evaluating K = 10 as an experimental
latency optimization.

The result is specific to the development dataset.

## 8. Experimental configuration comparison

| Metric | V1 | V2 | V3 |
|---|---:|---:|---:|
| Recall@4 | 0.8502 | 0.8883 | 0.9042 |
| Precision@4 | 0.4524 | 0.4643 | 0.4762 |
| MRR@4 | 0.8810 | 0.9286 | 0.9286 |
| Hit@4 | 0.9524 | 1.0000 | 1.0000 |
| Evidence coverage | 0.9048 | 0.9524 | 1.0000 |

Configuration definitions:

- V1: metadata-enriched corpus, K20, N4.
- V2: domain enrichment, K10, N4.
- V3: domain enrichment and composite retrieval, K10, N4.

These are development results, not independent
holdout results.

## 9. Error analysis

### RAG_013 - Vocabulary mismatch

The baseline failed to retrieve the expected
self-financing evidence.

Domain enrichment recovered the expected section.

The vocabulary enrichment was informed by this
development error.

This result is not independent generalization evidence.

### RAG_017 - Product comparison

V2 omitted evidence concerning Credit Direct.

V3 recovered SRC001-S01.

Evidence coverage:

- V2: 0.50.
- V3: 1.00.

### RAG_019 - Normal and complementary credit

V2 omitted evidence concerning complementary credit.

V3 recovered SRC002-S12.

Evidence coverage:

- V2: 0.50.
- V3: 1.00.

The observed improvements concern annotated evidence
groups, not final generated answer correctness.

## 10. Composite retrieval latency

| Configuration | Approximate mean latency |
|---|---:|
| V2 | 407 ms |
| V3 | 489 ms |

The additional targeted retrieval operations increase
processing time for supported composite questions.

The final recommendation must consider this trade-off.

## 11. Confidence calibration

Calibration dataset:

- 40 questions.
- 20 positive questions.
- 20 negative questions.
- 63 evaluated threshold configurations.

| Configuration | Calibration accuracy | Gold semantic accuracy |
|---|---:|---:|
| Strict | 97.50% | 66.67% |
| Permissive | 92.50% | 79.17% |

The observed degradation indicates limited threshold
generalization.

No automatic semantic rejection threshold was activated.

The agent remains responsible for evidence sufficiency
verification.

## 12. Software validation checkpoints

| Checkpoint | Recorded result |
|---|---|
| Structured rate validation | 20/20 |
| Savings plan validation | 6/6 |
| Download and integrity tests | 16/16 |
| Stable integration environment | 291/291 tests |
| Experimental branch | 250/250 tests |
| TP2 component reuse comparisons | 4/4 |

These counts refer to different validation checkpoints.

They must not be added together as a single test total.

Stable integration reference:

33ea8fe

Experimental validation reference:

1a78f27157b0e1c27aca9b407b7d0a4e730332ba

## 13. Independent reconstruction

The integration lead independently reconstructed
the stable retrieval environment.

Recorded verification:

- Three official documents downloaded.
- Three source SHA-256 checks passed.
- Twenty-nine documentary sections reconstructed.
- Thirty-two FAISS vectors of dimension 384.
- Twenty structured rate checks passed.
- Three real retrieval smoke tests passed.
- 291 integration tests passed.

This provides evidence that the stable implementation
can be reconstructed outside the original P1 environment.

## 14. NLP component traceability

The Sahla TP2 exercise was completed retrospectively
on December 24, 2026.

The original CreditAI reranker was reused in the
separate TP2 environment.

Four aggregate metric comparisons passed.

The integration lead reviewed the initial delivery.

Requested notebook corrections were addressed and
the corrected archive was delivered.

This does not establish historical reuse of a
previously completed TP2 deliverable.

See docs/nlp_reuse_traceability.md.

## 15. Independent holdout evaluation

Status: PENDING.

Expected dataset:

    tests/fixtures/rag/retrieval_holdout.jsonl

Expected number of questions: 20.

The three configurations remain frozen.

The evaluation must include:

- Dataset integrity and annotation validation.
- Duplicate and semantic overlap review.
- Positive semantic retrieval metrics.
- Exact reference evaluation when applicable.
- Negative question evidence review.
- Retrieval latency.
- Paired bootstrap confidence intervals.
- Per-question error analysis.
- Final configuration recommendation.

The evaluator and statistical analyzer are implemented
and covered by automated tests.

No independent holdout performance is claimed yet.

## 16. Recorded evidence files

| File | Purpose |
|---|---|
| rag/results/gold_evaluation.jsonl | Development retrieval results |
| rag/results/calibration_scores.jsonl | Confidence scores |
| rag/results/calibration_thresholds.json | Threshold comparison |
| rag/results/top_k_experiment.json | Candidate count comparison |
| rag/results/enrichment_experiment.json | Domain enrichment comparison |
| rag/results/composite_experiment.json | Composite retrieval comparison |
| data/source_checksums.json | Official source integrity |
| data/sources_manifest.csv | Data provenance |
| data/structured/savings_plans.csv | Validated savings plans |
| data/structured/credit_rates.csv | Synthetic rate assumptions |

## 17. Known limitations

- Limited documentary scope.
- Small corpus size.
- Synthetic Credit Direct rates.
- Unknown effective dates for published savings rates.
- Manual application form summary.
- Development-informed retrieval optimization.
- Limited composite query patterns.
- Unpinned model repository revisions.
- Uncalibrated cross-encoder scores.
- Pending independent holdout evaluation.
- No final agent quality claim based solely on retrieval.

## 18. Final validation status

Data Engineering: VALIDATED.

Structured datasets: VALIDATED.

Stable V1 retrieval: VALIDATED AND INTEGRATED.

Experimental V2 and V3: IMPLEMENTED AND DEVELOPMENT-TESTED.

Independent evaluation framework: IMPLEMENTED AND TESTED.

Independent benchmark: PENDING.

Final retrieval configuration: PENDING.

Final agent validation: outside the P1 evaluation scope.

The P1 implementation is ready for independent
retrieval comparison without further model tuning.


## Final delivery update - 2026-12-24

V2 is now implemented as the operational semantic retrieval configuration on feature/rag-v2.

The complete regression suite passed 258/258 tests.

See [P1 final delivery](p1_final_delivery.md) for the latest benchmark, validation, architecture and limitations.
