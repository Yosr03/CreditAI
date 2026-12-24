# CreditAI - P1 Technical Architecture

## 1. Responsibility

P1 - Nour Essaied

Scope:

- Data Engineering.
- Documentary corpus construction.
- Structured financial datasets.
- Information Retrieval.
- NLP component integration.
- Retrieval optimization and evaluation.
- Data provenance and reproducibility.

Agent orchestration, financial tool implementation,
guardrails and final agent evaluation are handled
by the other project contributors.

## 2. Global architecture

```mermaid
flowchart TD
    A[BH Bank official documents] --> B[Secure HTTPS download]
    B --> C[SHA-256 verification]
    C --> D[HTML extraction]
    C --> E[PDF manual visual summary]
    D --> F[Cleaning and structuring]
    E --> F
    F --> G[29 documentary sections]
    G --> H[Metadata enrichment]
    H --> I[Chunking 500 / 100]
    I --> J[32 documentary chunks]
    J --> K[Multilingual E5 embeddings]
    K --> L[FAISS IndexFlatIP]

    D --> M[27 savings plans]
    N[Synthetic academic rate grid] --> O[4 credit rate bands]

    Q[User question via Agent] --> R[Document Tool]
    R --> S{Exact reference supplied?}
    S -->|Yes| T[Exact reference matching]
    S -->|No| U[Dense retrieval]
    L --> U
    G --> T
    T --> V[Cross-encoder reranking]
    U --> V
    V --> W[Top 4 passages and sources]
    W --> X[Agent evidence verification]

    M --> Y[Savings Plan Tool]
    O --> Z[Rate Tool]
    Y --> AA[Agent financial reasoning]
    Z --> AA
    X --> AB[Agent response]
    AA --> AB
```

This diagram describes logical responsibilities.

The stable integrated V1 uses native FAISS retrieval.
The experimental branch provides a LangChain adapter.

V2 and V3 remain experimental until independent evaluation.

## 3. Data Engineering layer

### Input sources

| Identifier | Source | Format |
|---|---|---|
| SRC001 | Credit Direct | HTML |
| SRC002 | Epargne Logement Classique | HTML |
| SRC005 | Demande de credit habitat | PDF |
| SYN001 | Synthetic credit rate grid | CSV |

SRC001, SRC002 and SRC005 originate from BH Bank.

SYN001 is an academic simulation dataset and must never
be represented as an official bank rate grid.

### Preparation pipeline

| Stage | Script | Responsibility |
|---|---|---|
| 1 | download_documents.py | Secure download and integrity verification |
| 2 | extract_html_documents.py | Extract HTML content and tables |
| 3 | extract_habitat_form.py | Structure the manual PDF summary |
| 4 | clean_html_blocks.py | Remove irrelevant HTML content |
| 5 | build_corpus.py | Construct documentary sections |
| 6 | enrich_corpus.py | Add embedding context and metadata |

The prepare_corpus.py orchestrator executes all six stages.

A failed subprocess stops the pipeline.

## 4. Separation of data resources

```mermaid
flowchart LR
    A[Data Engineering] --> B[Documentary corpus]
    A --> C[Structured financial datasets]
    B --> D[RAG retrieval]
    C --> E[Financial tools]
    D --> F[Documentary evidence]
    E --> G[Deterministic calculations]
    F --> H[Agent]
    G --> H
```

The documentary corpus contains textual evidence.

The structured datasets provide numerical inputs
for deterministic financial tools.

Synthetic rates are excluded from the official
documentary corpus.

## 5. Documentary data model

Each documentary section preserves:

- document_id
- source_id
- source_type
- title
- institution
- page
- section
- reference
- reference_type
- product_ids
- url
- language
- is_synthetic
- extraction_method
- original_block_indices
- text

The enriched corpus additionally contains embedding_text.

The text field preserves documentary evidence.

The embedding_text field supplies contextual information
for retrieval.

Domain enrichment modifies embedding context only,
not the original evidence.

## 6. Indexing architecture

```mermaid
flowchart LR
    A[29 sections] --> B[Chunking]
    B --> C[32 chunks]
    C --> D[E5 bi-encoder]
    D --> E[32 x 384 embeddings]
    E --> F[Normalization]
    F --> G[FAISS IndexFlatIP]
```

Technical parameters:

- Chunk target: 500 characters.
- Overlap target: 100 characters.
- Financial tables preserved.
- Embedding model: intfloat/multilingual-e5-small.
- Vector dimension: 384.
- Similarity: inner product on normalized vectors.
- Execution: CPU.

The vector index is associated with corpus integrity
metadata to detect incompatible snapshots.

## 7. Online retrieval architecture

### Semantic retrieval

1. Validate the incoming query.
2. Encode the query using the E5 query prefix.
3. Retrieve candidate chunks from FAISS.
4. Score candidate passages with the cross-encoder.
5. Select the four highest-ranked passages.
6. Return passages and traceable sources.

### Exact reference retrieval

1. Validate the supplied reference.
2. Match documentary identifiers and reference fields.
3. Return not_found if no match exists.
4. Request clarification for multiple matching sources.
5. Rerank chunks from matching records.
6. Return the selected passages and sources.

### LangChain integration

The experimental CreditDocumentRetriever implements
the LangChain BaseRetriever interface.

It wraps the existing FAISS and reranking components.

The public search_documents interface remains compatible
with the Document Tool.

## 8. Experimental retrieval configurations

```mermaid
flowchart TD
    Q[User query] --> A[V1]
    Q --> B[V2]
    Q --> C[V3]

    A --> D[Metadata-enriched embeddings]
    D --> E[FAISS Top 20]
    E --> F[Cross-encoder Top 4]

    B --> G[Domain-enriched embeddings]
    G --> H[FAISS Top 10]
    H --> I[Cross-encoder Top 4]

    C --> J[Composite query detection]
    J --> K[Targeted subqueries when supported]
    K --> L[Domain-enriched retrieval]
    L --> M[Candidate fusion and reranking]
    M --> N[Top 4 passages]
```

V1 is the stable baseline.

V2 adds domain vocabulary enrichment and reduces Top K.

V3 adds targeted retrieval for supported composite
question patterns.

The configurations are frozen for independent evaluation.

## 9. Interface with the agent

Public entry point:

    rag.pipeline.search_documents(query, exact_reference=None)

The response includes:

- status
- data
- sources
- message

The agent receives documentary passages rather than
a generated financial answer.

The retrieval layer does not decide whether a customer
qualifies for a loan.

A successful retrieval status does not guarantee
that sufficient evidence exists.

See docs/interfaces.md for the shared interface contract.

## 10. Evaluation architecture

```mermaid
flowchart TD
    A[Development dataset] --> D[Retrieval evaluation]
    B[Calibration dataset] --> E[Confidence analysis]
    C[Independent holdout dataset] --> F[V1 V2 V3 comparison]
    D --> G[Recorded development results]
    E --> H[Threshold generalization analysis]
    F --> I[Paired statistical analysis]
    I --> J[Human evidence review]
    J --> K[Final configuration recommendation]
```

Development and calibration results are available.

The independent holdout dataset is pending.

Final agent evaluation is a separate responsibility.

## 11. Reproducibility and reliability

- Source manifest and provenance.
- SHA-256 source integrity checks.
- Verified HTTPS and hostname validation.
- Fail-fast preparation pipeline.
- Structured dataset validation.
- Corpus fingerprint verification.
- Recorded retrieval experiments.
- Automated unit and integration tests.
- Independent reconstruction evidence.

## 12. Architectural boundaries

The P1 layer retrieves evidence and supplies structured
data to financial tools.

It does not implement:

- Final loan approval.
- Autonomous financial decision-making.
- Agent orchestration.
- Final response guardrails.
- Final LLM selection.

The system remains an academic decision-support
prototype, not a production banking approval system.

## 13. Current status

- Data Engineering: implemented.
- Structured datasets: validated.
- Stable V1: integrated.
- Experimental V2 and V3: implemented and frozen.
- LangChain adapter: implemented on experimental branch.
- Independent evaluation scripts: implemented.
- Independent holdout results: pending.
- Final retrieval configuration: not yet selected.


## Final delivery update - 2026-12-24

V2 is now implemented as the operational semantic retrieval configuration on feature/rag-v2.

The complete regression suite passed 258/258 tests.

See [P1 final delivery](p1_final_delivery.md) for the latest benchmark, validation, architecture and limitations.
