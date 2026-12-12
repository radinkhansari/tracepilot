# TracePilot
Evidence-driven incident investigation for software systems.

TracePilot will correlate telemetry, GitHub changes and operational knowledge to rank root-cause hypotheses, cite evidence and abstain when evidence is insufficient.

## Status
Initial foundation; no production accuracy claims. See [architecture](docs/architecture.md).

## Local development
Python 3.12+. Run `PYTHONPATH=src python -m unittest discover -s tests -v`.

## Offline demo
Run `PYTHONPATH=src python -m tracepilot.cli examples/incident.json`.
The bundled synthetic fixture demonstrates evidence correlation and retrieval
precision/recall. It does not establish real-world root-cause accuracy.
No API keys, model downloads or paid services are needed. Current triage is
deterministic; local LLM reasoning and live telemetry remain future work.

## Local REST API
Install the free dependencies with `python -m pip install -e '.[api]'`.
Start `uvicorn tracepilot.api:app --host 127.0.0.1 --port 8000`.
Open http://127.0.0.1:8000/docs to submit an incident and inspect evidence.
The service is intended for local development, not public deployment.

## Optional local neural retrieval
Install `python -m pip install -e '.[ml]'` and provision compatible
SentenceTransformer and optionally CrossEncoder model directories on your
own machine (for example BGE embedding and reranker models). No hosted
inference is used. Models are loaded on CPU from local files only.
```python
from tracepilot.models import LocalModels
from tracepilot.investigation import investigate
models = LocalModels("/path/to/embedding", "/path/to/reranker")
# incident and evidence are domain objects.
report = investigate(incident, evidence, embed=models.embed, rerank=models.rerank)
```
The default API and CLI remain lexical and require no weights.
The neural integration is covered by mocked tests, not a measured model benchmark.

## Optional local LLM
With Ollama running on your machine and a compatible model already installed:
`PYTHONPATH=src python -m tracepilot.cli examples/incident.json --local-model YOUR_MODEL`.
The application sends a bounded evidence prompt only to localhost, never pulls
a model automatically, and validates cited evidence IDs. Hypotheses remain
tentative; citation existence does not establish entailment or causality.

## Retrieval evaluation
Run `PYTHONPATH=src python -m tracepilot.benchmark examples`.
Reports macro Precision@K, Recall@K, MRR and NDCG for labeled replay JSON
cases. These are synthetic smoke tests, not an estimate of production accuracy.

### Add telemetry to a replay
Pass `--prometheus-query 'up'` to read the 30 minutes preceding the incident
from a local Prometheus server (port 9090 by default). Use a service-specific
PromQL selector when your server monitors multiple services.
Pass `--jaeger-export PATH` to include spans from a local Jaeger JSON export.
The report includes source error types when an optional input fails.
Fixture metrics are omitted when extra evidence sources are requested.
