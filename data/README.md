# CreditAI - Data Engineering

## 1. Scope

CreditAI focuses on BH Bank housing credit products:

- HOME_DIRECT: Credit Direct.
- HOME_SAVINGS: Epargne Logement Classique.
- HOME_SAVINGS_COMPLEMENTARY: complementary savings credit component.

The complementary component is not assumed to be independently available.

## 2. Data sources

| Source | Format | Content | Synthetic |
|---|---|---|---|
| SRC001 | HTML | Credit Direct financing conditions | No |
| SRC002 | HTML | Savings plans and published credit rates | No |
| SRC005 | PDF | Housing credit application form | No |
| SYN001 | CSV | Academic credit rate grid | Yes |

Sources were collected on 2026-12-23.

Source URLs, provenance and limitations are recorded in
sources_manifest.csv.

## 3. Document preparation pipeline

The prepare_corpus.py script executes six consecutive stages:

1. download_documents.py
2. extract_html_documents.py
3. extract_habitat_form.py
4. clean_html_blocks.py
5. build_corpus.py
6. enrich_corpus.py

Each stage is executed with the current Python interpreter.
The pipeline stops immediately if a stage fails.

## 4. Generated documentary artifacts

| File | Size in bytes |
|---|---:|
| SRC001_blocks.json | 4040 |
| SRC001_clean.json | 3603 |
| SRC002_blocks.json | 11541 |
| SRC002_clean.json | 11896 |
| SRC005.json | 5766 |
| corpus.jsonl | 26226 |
| corpus_enriched.jsonl | 42210 |

These sizes describe the validated local snapshot.

The corpus contains 29 documentary sections:

- SRC001: 6 sections.
- SRC002: 16 sections.
- SRC005: 7 sections.

The enriched corpus preserves original documentary text
and adds metadata-based embedding context.

Synthetic credit rates are excluded from the documentary corpus.

## 5. Structured financial datasets

### credit_rates.csv

- Four synthetic interest rate bands.
- Amount-dependent annual nominal rates.
- Twenty validation checks passed.
- Academic simulation only.
- Not official BH Bank rates or lending limits.
- Synthetic provenance documented in structured/SYN001.md.

### savings_plans.csv

- Twenty-seven records extracted from SRC002.
- Three savings regimes and nine categories.
- Published normal credit rate: 5%.
- Published complementary credit rate: 5.75%.
- Six validation checks passed.
- Published rate effective dates remain unknown.

Savings duration and credit repayment duration are distinct.

Minimum savings contributions must not be confused with
capitalized savings.

Listed credit amounts do not establish customer eligibility
or bank approval.

## 6. Secure download and snapshot integrity

The downloader uses truststore==0.10.5 with a dedicated
TLS context and the operating system trust store.

Security guarantees:

- TLS certificate verification remains enabled.
- Hostname verification remains enabled.
- Only HTTPS URLs and HTTPS redirects are accepted.
- No global SSL configuration is modified.
- SHA-256 checksums are verified against source_checksums.json.
- Existing local documents are also verified.
- Invalid or modified documents are rejected.
- Temporary files are used before final publication.

Network resilience:

- Timeout: 120 seconds per operation.
- Maximum attempts: three.
- Exponential backoff: two and four seconds.
- Temporary network errors and incomplete transfers are retried.
- Certificate errors and checksum mismatches are not ignored.

Security and retry tests: 16/16 passed.

## 7. Corpus reproducibility

Original corpus SHA-256:

754C35A77C7D4A9591BEA148CA65D44039D34F3877F287B32822024FBF92B64D

Enriched corpus SHA-256:

630DFEEA6F5836581F07E8268D4B738C86ED988117C5FF0FE49A1F6DA4F3382F

Validated properties:

- Identical documentary identifiers.
- Twenty-nine sections in both corpus versions.
- No modification of original documentary text.
- Embedding context available in the enriched corpus.
- Three verified source document checksums.
- Independent reconstruction on the integration environment.

## 8. Integration with CreditAI

The data engineering layer supplies two independent resources:

### Documentary retrieval

data/curated/corpus_enriched.jsonl

Consumed by the RAG pipeline to produce:

- 32 documentary chunks.
- 384-dimensional embeddings.
- FAISS vector index.
- Retrieved passages with traceable sources.

### Financial tools

data/structured/credit_rates.csv
data/structured/savings_plans.csv

Consumed by the Rate Tool and Savings Plan Tool.

V1 is retained as the historical baseline.
V2 is the recommended operational retrieval configuration.
V3 remains experimental.
Independent human review of the holdout remains pending.

## 9. Reproduction

Use Python 3.11 and run from the repository root:

    python -m pip install -r rag/requirements.txt
    python -m pip check
    python data/prepare_corpus.py
    python data/extract_savings_plans.py
    python data/validate_credit_rates.py
    python -m rag.build_index

Expected outputs:

- Three verified source documents.
- Twenty-nine documentary sections.
- Twenty-seven savings plans.
- Four synthetic credit rate bands.
- Thirty-two FAISS vectors of dimension 384.

## 10. Known limitations

- Official HOME_DIRECT interest rates remain unavailable
  in the collected documentary snapshot.
- Synthetic rates must always be disclosed.
- Published savings rate effective dates remain unknown.
- SRC005 is a manual visual summary of four scanned pages,
  not an exhaustive OCR transcription.
- HTML extraction depends on the collected page structure.
- Internal section identifiers are not official banking references.
- The corpus covers BH Bank housing credit products only.
- Source integrity does not guarantee that published conditions
  remain current.
- Raw documents and generated corpus files are not published
  pending verification of redistribution permissions.

## 11. Troubleshooting

If a remote server is temporarily unavailable, retry later
or use an existing verified local snapshot.

Never disable TLS verification to resolve certificate errors.

If a checksum differs, stop reconstruction and investigate.
Do not automatically update the checksum manifest.

A changed source snapshot requires renewed corpus validation
and retrieval evaluation.


## Final delivery update - 2026-12-24

V2 is now implemented as the operational semantic retrieval configuration on feature/rag-v2.

The complete regression suite passed 258/258 tests.

See [P1 final delivery](../docs/p1_final_delivery.md) for the latest benchmark, validation, architecture and limitations.


## Collective integration note

The P3 integration branch recorded 22/22 security and retry tests.
The earlier P1 result of 16/16 remains a historical validation result.
The original P3 holdout is preserved as retrieval_holdout_legacy_p3.jsonl.
It is not the canonical V3.1 P1 holdout.
