# CreditAI

## Reliable Agentic RAG for Credit Decision Intelligence

Academic NLP engineering project.

Case 2: Credit and Financing Advisory.

## Architecture

User -> Input Guardrails -> LangGraph Agent
     -> Business Tools -> Output Guardrails -> Response

## Technology Stack

- Python 3.11
- LangChain
- FAISS
- Bi-Encoder
- Cross-Encoder
- LangGraph
- Ollama
- NeMo Guardrails

## Team Responsibilities

| Member | Responsibility | Branch |
|---|---|---|
| Person 1 | Dataset and RAG | feature/data-rag |
| Person 2 | Agent and Financial Tools | feature/agent-tools |
| Person 3 | Reliability and Evaluation | feature/reliability-eval |

## Git Workflow

- main: stable release
- develop: integration
- feature branches: individual development

All integrations must use Pull Requests.

## Disclaimer

Academic prototype. Not a real banking decision system.
Synthetic data must be explicitly identified.

## Status

Project initialization.
