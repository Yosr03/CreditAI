# CreditAI - P1 Technical Choices

## 1. Data source selection

### Why BH Bank?

A single banking institution provides a controlled
documentary scope and reduces inconsistencies between
different credit policies.

The selected documents cover housing credit conditions,
savings plans and application information.

The scope is intentionally limited to housing credit.

### Why separate official and synthetic data?

Official Credit Direct interest rates were unavailable
in the collected documents.

Synthetic rates were introduced exclusively for academic
financial simulations.

They are explicitly identified through source metadata
and excluded from the official documentary corpus.

This prevents synthetic assumptions from being presented
as published banking conditions.

## 2. Document extraction

### Why BeautifulSoup?

BeautifulSoup provides structured HTML parsing and
supports the extraction of headings, paragraphs and tables.

This is more appropriate than extracting all visible
website text without preserving document structure.

### Why a manual PDF summary?

The housing credit application PDF contains scanned pages.

A manual visual summary was selected to preserve the
relevant application sections without introducing
unverified OCR transcription errors.

This approach is suitable for the small collected corpus
but would not scale efficiently to thousands of documents.

The resulting summary is not a verbatim transcription.

## 3. Semantic document preparation

### Why semantic sections?

Banking documents contain distinct conditions concerning
eligibility, rates, durations, guarantees and financing.

Preserving these sections improves evidence traceability
and reduces unrelated content within retrieval units.

The resulting corpus contains 29 documentary sections.

### Why 500 characters with 100 characters overlap?

These parameters follow the workshop retrieval baseline.

They provide a practical compromise between contextual
completeness and retrieval granularity.

Overlap reduces information loss at chunk boundaries.

Financial tables are preserved as complete units because
splitting them could separate amounts from their categories.

These parameters were not selected through an exhaustive
chunk-size optimization experiment.

### Why separate text and embedding_text?

The text field preserves original documentary evidence.

The embedding_text field includes additional retrieval
context, such as metadata and domain vocabulary.

This separation improves retrieval opportunities without
altering the evidence returned to the agent.

## 4. Embedding model selection

### Selected model

intfloat/multilingual-e5-small

### Justification

- Multilingual semantic retrieval.
- Suitable for French banking questions.
- Compact 384-dimensional representations.
- Compatible with CPU execution.
- Supports explicit query and passage prefixes.
- Practical integration with FAISS.

The small model reduces computational requirements.

Larger embedding models could improve retrieval quality
but would require additional evaluation and resources.

No exhaustive comparison of embedding models was performed.

## 5. Vector index selection

### Selected technology

FAISS IndexFlatIP

### Why FAISS?

- Local execution.
- No external database server required.
- Efficient vector similarity search.
- Compatible with normalized E5 embeddings.
- Reproducible indexing for a small corpus.

With normalized vectors, inner product corresponds
to cosine similarity.

### Why IndexFlatIP?

The corpus contains only 32 indexed chunks.

Exact vector search is therefore computationally practical.

Approximate nearest-neighbor indexes would introduce
unnecessary complexity at this scale.

### Alternatives

Qdrant, Milvus and pgvector could be appropriate for
larger deployments requiring persistent database services,
metadata filtering or distributed infrastructure.

They were not benchmarked in this project.

FAISS was selected for architectural simplicity,
not because universal superiority was demonstrated.

## 6. Two-stage retrieval

### Why a bi-encoder?

A bi-encoder independently encodes queries and passages.

Document embeddings can be computed in advance,
allowing efficient candidate retrieval.

However, independent encoding may miss fine-grained
relationships between a query and a passage.

### Why a cross-encoder?

Selected model:

cross-encoder/mmarco-mMiniLMv2-L12-H384-v1

A cross-encoder jointly processes a query and a passage.

It can capture more detailed semantic interactions
and improve candidate ranking.

Its computational cost is higher than dense retrieval.

It is therefore applied only to retrieved candidates.

### Observed reranking contribution

| Metric | FAISS Top 4 | V1 reranked Top 4 |
|---|---:|---:|
| Recall@4 | 0.6874 | 0.8502 |
| Precision@4 | 0.3690 | 0.4524 |
| MRR@4 | 0.7778 | 0.8810 |
| Evidence coverage | 0.8095 | 0.9048 |

The recorded development results support the usefulness
of the two-stage architecture on the evaluated corpus.

## 7. Candidate count optimization

The initial configuration uses Top K = 20.

Development experiments compared:

- K = 10
- K = 20
- K = 25
- K = 32

The evaluated final retrieval metrics remained unchanged
across these candidate counts.

Reducing K from 20 to 10 reduced observed reranking latency.

K = 10 was therefore selected for experimental V2 and V3.

This optimization remains subject to independent validation.

## 8. Exact reference retrieval

Semantic similarity does not guarantee reliable matching
of identifiers and documentary references.

Exact reference retrieval is handled separately.

The reference matcher uses normalized documentary fields
before reranking the corresponding chunks.

This reduces dependence on embedding similarity for
explicitly supplied references.

Missing references and ambiguous sources receive
distinct response statuses.

## 9. V2 - Domain vocabulary enrichment

### Identified problem

A user may express a banking concept using vocabulary
that differs from the official documentary terminology.

For example, personal contribution and self-financing
may describe closely related financing concepts.

### Proposed solution

Add domain-specific synonyms and contextual vocabulary
to embedding_text while preserving documentary text.

### Development observations

- Recall@4 increased from 0.8502 to 0.8883.
- MRR@4 increased from 0.8810 to 0.9286.
- Evidence coverage increased from 0.9048 to 0.9524.

The configuration also changes Top K from 20 to 10.

The domain vocabulary was informed by development errors.

These improvements must not be interpreted as independent
generalization evidence.

## 10. V3 - Composite query decomposition

### Identified problem

A single semantic query may retrieve several passages
about one product while omitting another requested product.

This is particularly problematic for comparison questions.

### Proposed solution

- Detect supported composite query patterns.
- Generate targeted product-specific subqueries.
- Retrieve relevant candidates for each component.
- Reserve selected component evidence.
- Combine candidates and rerank.
- Return four final passages.

### Supported patterns

- Credit Direct versus Epargne Logement.
- Normal savings credit versus complementary credit.

### Development observations

Evidence coverage increased from 0.50 to 1.00
for RAG_017 and RAG_019.

Overall evidence coverage increased from 0.9524 to 1.0000
on the 21 positive semantic development questions.

The additional retrieval operations increase latency.

The method supports predefined patterns rather than
unrestricted natural-language decomposition.

## 11. LangChain integration

LangChain was introduced through a custom BaseRetriever
adapter on the experimental branch.

The adapter wraps the existing FAISS and cross-encoder
components rather than replacing the retrieval engine.

Benefits:

- Standard retriever interface.
- Compatibility with LangChain Document objects.
- Separation between retrieval and agent orchestration.
- Preservation of the existing public response contract.

The stable integrated V1 remains available.

## 12. Confidence and abstention

Raw cross-encoder scores are not calibrated probabilities.

Confidence thresholds were evaluated on a separate
calibration dataset.

The strict threshold achieved 97.5% calibration accuracy
but only 66.67% accuracy on the evaluated Golden Dataset
semantic questions.

This difference indicates limited threshold generalization.

Automatic semantic rejection was therefore not enabled.

The retrieval layer returns candidate evidence.

The agent must verify whether the evidence is sufficient
before generating a final answer.

## 13. Independent evaluation strategy

Development experiments informed the construction of
V2 and V3.

Reusing only these questions for final selection would
risk optimistic performance estimates.

An independent set of 20 annotated questions is planned.

The three configurations remain frozen.

The evaluation will compare:

- Recall and precision.
- Reciprocal rank.
- Evidence coverage.
- Retrieval latency.
- Exact reference performance.
- Human evidence review.
- Paired bootstrap confidence intervals.

The final recommendation must consider retrieval quality,
evidence completeness, latency and uncertainty.

No final configuration has been selected.

## 14. Reproducibility and security

SHA-256 checksums verify that source documents match
the collected reference snapshot.

TLS and hostname verification remain enabled.

The preparation pipeline stops when a subprocess fails.

Structured datasets are validated before integration.

These measures reduce silent data corruption and improve
experimental reproducibility.

Model repository revisions are not yet pinned, which
remains a reproducibility limitation.

## 15. Summary

The selected architecture prioritizes:

- Traceable documentary evidence.
- Separation of official and synthetic information.
- CPU-compatible retrieval.
- Semantic ranking quality.
- Controlled composite retrieval.
- Reproducibility.
- Explicit limitations.

The technical choices are justified by project constraints
and recorded experiments.

They do not establish universal superiority over
alternative technologies.


## Final delivery update - 2026-12-24

V2 is now implemented as the operational semantic retrieval configuration on feature/rag-v2.

The complete regression suite passed 258/258 tests.

See [P1 final delivery](p1_final_delivery.md) for the latest benchmark, validation, architecture and limitations.
