# Architecture
## MVP
Read-only GitHub and telemetry adapters normalize immutable evidence with source, timestamps and service identifiers. Hybrid retrieval supplies evidence to a bounded investigation workflow. Every claim references existing evidence IDs; unsupported hypotheses are rejected or escalated.

## Boundaries
- Adapters: external APIs, pagination, timeouts and retry policy.
- Domain: typed incidents, evidence and hypotheses; provider-independent.
- Retrieval: lexical baseline, then embeddings and reranking.
- Investigations: deterministic tool execution and bounded reasoning.
- Evaluation: frozen incident snapshots, failure-family holdout, accuracy, citation support, cost and latency.
- API/UI: asynchronous investigations and source inspection.

## Threat model
Treat logs, repository content and retrieved documents as untrusted. Never execute embedded instructions. Redact credentials before persistence and model calls. No write-capable operational tools in MVP.

## Milestones
1. Domain model and tests.
2. GitHub integration and telemetry replay.
3. Retrieval baseline and evaluation.
4. Hybrid retrieval and model adapters.
5. LangGraph orchestration, API, UI and observability.
