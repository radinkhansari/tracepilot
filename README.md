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
