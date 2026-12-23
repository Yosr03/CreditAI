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
- PDF extraction pending.
- RAG integration pending.
