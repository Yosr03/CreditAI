# CreditAI - Shared Technical Interfaces

Version: 1.0
Python: 3.11
Currency: TND

## 1. Component ownership

| Component | Owner |
|---|---|
| data/ | Person 1 |
| rag/ | Person 1 |
| tools/ | Person 2 |
| agent/ | Person 2 |
| config.py | Person 2 |
| main.py | Person 2 |
| guardrails/ | Person 3 |
| evaluation/ | Person 3 |

## 2. General conventions

- All public interfaces return JSON-serializable dictionaries.
- Monetary values are expressed in TND.
- Duration is expressed in months.
- Annual nominal rates are expressed as percentages.
- Debt ratios are expressed as decimals.
- Example: annual rate 9.5 means 9.5 percent.
- Example: debt ratio 0.40 means 40 percent.
- Missing information must never be invented.
- Synthetic data must be explicitly identified.
- Technical exceptions must be handled.
- Sources must be traceable.
- Financial calculations exclude fees and insurance
  unless explicitly documented.

## 3. Shared source schema

    {
        "source_id": "DOC_001",
        "source_type": "document",
        "title": "Credit conditions",
        "reference": "Section 2",
        "page": 1,
        "url": null,
        "is_synthetic": true
    }

Allowed source types:

- document
- structured
- calculation

The example is illustrative and not a real source.

## 4. Shared tool response

    {
        "status": "ok",
        "data": {},
        "sources": [],
        "message": ""
    }

Allowed statuses:

- ok
- not_found
- invalid_input
- needs_clarification
- error

## 5. Person 1 - RAG interface

Module: rag/pipeline.py

    def search_documents(
        query: str,
        exact_reference: str | None = None
    ) -> dict:
        ...

Expected data:

    {
        "passages": [
            {
                "chunk_id": "CHUNK_001",
                "source_id": "DOC_001",
                "text": "Illustrative passage",
                "score": 0.85
            }
        ]
    }

Responsibilities:

- Reuse the first NLP deliverable.
- Retrieve relevant passages.
- Apply cross-encoder reranking.
- Support exact document references.
- Return source metadata.
- Return not_found when appropriate.
- Do not generate the final answer.

## 6. Structured rate dataset

Path: data/structured/credit_rates.csv

Required columns:

- rate_id
- product_id
- min_amount_tnd
- max_amount_tnd
- min_duration_months
- max_duration_months
- annual_nominal_rate_pct
- effective_date
- source_id
- is_synthetic

Amount intervals:

- Lower bound inclusive.
- Upper bound exclusive.
- Final applicable amount interval upper bound inclusive.

Duration bounds are inclusive.

Rows must not create ambiguous overlapping
rate conditions for the same product.

Use a monetary precision of 0.001 TND.
Document effective-date selection rules.

## 7. Person 2 - Business tools

### Tool 1 - Document retrieval

Module: tools/document_tool.py

    def search_credit_documents(
        query: str,
        exact_reference: str | None = None
    ) -> dict:
        ...

Uses rag.pipeline.search_documents.

### Tool 2 - Credit rates

Module: tools/rate_tool.py

    def get_credit_rates(
        product_id: str,
        duration_months: int,
        amount_tnd: float | None = None
    ) -> dict:
        ...

If amount is missing, return applicable rate bands.
If amount is provided, return its matching rate band.

Return rate provenance and synthetic data status.

### Tool 3 - Debt capacity

Module: tools/debt_tool.py

    def calculate_debt_capacity(
        monthly_income_tnd: float,
        existing_monthly_debt_tnd: float,
        max_debt_ratio: float
    ) -> dict:
        ...

Expected data:

    {
        "monthly_income_tnd": 2500,
        "existing_monthly_debt_tnd": 0,
        "max_debt_ratio": 0.40,
        "max_monthly_payment_tnd": 1000
    }

Illustrative values only.

### Tool 4 - Credit simulation

Module: tools/simulation_tool.py

    def simulate_credit(
        duration_months: int,
        annual_nominal_rate_pct: float,
        amount_tnd: float | None = None,
        target_monthly_payment_tnd: float | None = None
    ) -> dict:
        ...

Exactly one of amount_tnd and
target_monthly_payment_tnd must be provided.

Expected data fields:

- mode
- amount_tnd
- monthly_payment_tnd
- duration_months
- annual_nominal_rate_pct
- total_repayment_tnd
- total_interest_tnd

Supports direct and inverse amortization calculations.

## 8. Sequential reasoning requirement

The maximum loan amount depends on the interest rate.
The interest rate also depends on the loan amount.

The agent must:

1. Retrieve the applicable debt rule.
2. Calculate available monthly payment.
3. Retrieve candidate rate bands.
4. Simulate candidate loan amounts.
5. Validate amount and rate consistency.
6. Compare feasible candidates.
7. Return the maximum admissible amount.

The agent must handle rate-band boundaries,
monetary rounding and guarantee termination.

Do not hide the complete workflow inside one tool.

## 9. Agent interface

Module: agent/runner.py

    def run_agent(
        question: str,
        thread_id: str
    ) -> dict:
        ...

Shared response:

    {
        "answer": "",
        "status": "answered",
        "sources": [],
        "tool_calls": [],
        "llm_calls": 0,
        "latency_ms": 0,
        "thread_id": "session_001"
    }

Allowed response statuses:

- answered
- abstained
- needs_clarification
- refused
- error

Tool trace schema:

    {
        "tool_name": "get_credit_rates",
        "arguments": {},
        "result": {},
        "latency_ms": 0
    }

## 10. Person 3 - Final pipeline

Module: guardrails/validation.py

    def run_pipeline(
        question: str,
        thread_id: str
    ) -> dict:
        ...

Execution order:

1. Input guardrails.
2. Agent execution when allowed.
3. Output guardrails.
4. Final response.

The response uses the shared agent response schema.

Latency and LLM calls include guardrails.

## 11. Evaluation categories

- no_tool
- single_tool
- composite_parallel
- composite_sequential
- no_answer
- out_of_scope
- exact_reference

The final evaluation must call run_pipeline.

Development mocks must not be used in final evaluation.

## 12. Git workflow

- main: stable release.
- develop: integration.
- feature/data-rag: Person 1.
- feature/agent-tools: Person 2.
- feature/reliability-eval: Person 3.

All feature integrations use Pull Requests
targeting develop.

Interface changes require team coordination.

## V2 - Housing savings integration

### Product identifiers

- HOME_DIRECT: direct housing credit.
- HOME_SAVINGS: normal housing savings credit.
- HOME_SAVINGS_COMPLEMENTARY: complementary component.

The complementary component is not assumed to be independently available.

### Savings Plan Tool

Module: tools/savings_tool.py

Function:

    get_savings_plans(
        savings_duration_months: int | None = None,
        category: str | None = None,
        monthly_savings_tnd: float | None = None
    ) -> dict

Production dataset:

    data/structured/savings_plans.csv

The tool returns the standard response envelope:

    status, data, sources, message

Successful data contains:

- product_id
- count
- plans
- is_synthetic
- eligibility_confirmed
- complementary_independent_availability

Each plan includes the original structured fields and:

- normal_product_id
- complementary_product_id
- combined_listed_credit_tnd
- rate_effective_date

Monthly savings is a budget ceiling.
All provided filters are combined.
Savings duration differs from repayment duration.

### Tool responsibilities

- Rate Tool: amount-dependent HOME_DIRECT rate bands.
- Savings Plan Tool: HOME_SAVINGS plans and published component rates.
- Debt Tool: calculation using a supplied debt ratio.
- Simulation Tool: direct and inverse repayment calculations.
- Document Tool: documented conditions and exact references.

Savings rates must not be inferred from HOME_DIRECT rate bands.

The debt ratio must be retrieved from documentary evidence
when required by the question. It must not be hardcoded.

### Combined savings credit

The agent may simulate normal and complementary components
separately and compare their combined monthly payments
with the available debt capacity.

The repayment duration must respect the selected plan limit.

Combined listed amounts do not establish eligibility or approval.
The complementary credit need must be established from
documented conditions and the financing situation.

Minimum savings contributions are not capitalized savings.

The published savings rate effective date is unknown.
Do not invent an effective date.

### Synthetic data

HOME_DIRECT rate bands are academic synthetic data.
Their amount boundaries are simulation boundaries,
not official BH Bank lending limits.

All answers derived from synthetic rates must disclose this fact.

### Testing

Test snapshots are reserved for reproducible tests.
Production tools must use production datasets.
No automatic fallback to test fixtures is permitted.
