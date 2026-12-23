# CreditAI - Data Engineering

## Scope
BH Bank housing credit products:
- HOME_DIRECT: Credit Direct
- HOME_SAVINGS: Epargne Logement Classique

## Datasets

### credit_rates.csv
- 4 synthetic interest rate bands.
- 20 validation checks passed.
- Academic simulation only.
- Not official BH Bank rates.

### savings_plans.csv
- 27 records extracted from SRC002.
- 3 savings regimes and 9 categories.
- Published annual rates: 5% and 5.75%.
- 6 validation checks passed.

## Traceability
- sources_manifest.csv
- structured/SYN001.md
- All source integrity checks passed.

## Reproduction
python data/inspect_documents.py
python data/extract_savings_plans.py
python data/validate_credit_rates.py

Raw documents must be collected locally before extraction.

## Known limitations
- Official HOME_DIRECT rates not yet verified.
- HOME_SAVINGS rate integration pending.
- Official rate effective dates unknown.
- SRC005 PDF extraction implemented through a manual visual summary; not OCR.
- Generated corpus integrated into the RAG pipeline; local test suite passed.

## Document preparation pipeline

The documentary corpus is built from three BH Bank sources:
- SRC001: Credit Direct
- SRC002: Epargne Logement Classique
- SRC005: Demande de credit habitat

### Requirements

Python 3.11, beautifulsoup4 and pymupdf.

### Reproduction

Run from the project root:

python data/prepare_corpus.py

### Generated output

data/curated/corpus_enriched.jsonl

The corpus contains 29 semantic sections:
- SRC001: 6 sections
- SRC002: 16 sections
- SRC005: 7 sections

Each record preserves source metadata and separates
documentary evidence from embedding context.

### Limitations

- SRC005 is a manual visual summary, not an OCR transcription.
- HTML grouping depends on the collected document structure.
- Internal section labels are not official banking references.
- Published PEL rate effective dates remain unknown.
- Synthetic Credit Direct rates remain separate from the corpus.
- Remote downloading has not yet been tested on a clean environment.
- Source checksums are recorded in source_checksums.json.
- Raw documents and generated corpus files are not published
  pending verification of redistribution permissions.


## Secure document download and snapshot integrity

The document downloader uses truststore==0.10.5 with
a dedicated TLS context and the operating system trust store.

Security guarantees:

- TLS certificate verification remains enabled.
- Hostname verification remains enabled.
- Only HTTPS URLs and HTTPS redirects are accepted.
- No global SSL configuration is modified.
- SHA-256 checksums are verified against source_checksums.json.
- Modified or invalid documents are rejected before being saved.
- Existing local documents are also checked.
- Temporary files are used before final publication.

Network resilience:

- Network timeout: 120 seconds per operation.
- Maximum attempts: 3.
- Exponential backoff: 2 and 4 seconds.
- Temporary network errors and incomplete transfers are retried.
- Certificate errors and checksum mismatches are not ignored.

### Reconstruction

From the repository root:

    python -m pip install -r rag/requirements.txt
    python -m pip check
    python data/download_documents.py
    python data/prepare_corpus.py
    python -m rag.build_index

Expected results:

- Three verified source documents.
- 29 documentary sections.
- 32 FAISS vectors of dimension 384.

### Validation evidence

Validated on Windows with Python 3.11.9.

All three documents were successfully downloaded into a
temporary directory and matched the reference SHA-256 snapshot.

The same three SHA-256 checksums were independently
confirmed on the Agent and Tools integration environment.

Security and retry tests: 22/22 passed.

### Troubleshooting

If the remote server is temporarily unavailable, retry later
or use an existing verified local snapshot.

Never disable TLS verification to resolve certificate errors.

If a checksum differs, stop reconstruction and investigate
the source change. Do not automatically update the checksum
manifest, as this would invalidate snapshot reproducibility.

