# TracePilot
Evidence-driven incident investigation for software systems.

TracePilot will correlate telemetry, GitHub changes and operational knowledge to rank root-cause hypotheses, cite evidence and abstain when evidence is insufficient.

## Status
Initial foundation; no production accuracy claims. See [architecture](docs/architecture.md).

## Local development
Python 3.12+. Run `PYTHONPATH=src python -m unittest discover -s tests -v`.
