# TracePilot local handoff

The local release includes the CLI, REST API, dashboard, SQLite report
storage, read-only telemetry collection, and reproducible evaluation.
Keyword retrieval works without model files or service accounts.
Optional features run with local software and public model downloads.
No paid dependency is required for this release.

## Start

From the repo root with Python 3.12 or newer:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[api,graph]'
python -m tracepilot.cli examples/incident.json
python -m tracepilot.benchmark examples
TRACEPILOT_DB=tracepilot.db uvicorn tracepilot.api:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/) and paste
[`examples/incident.json`](../examples/incident.json). Submit an
investigation and use the returned ID to retrieve the saved report.
The CLI is available directly from a checkout with `PYTHONPATH=src` if
you only want the keyword replay and benchmark.

## Verify

```bash
python -m unittest discover -s tests -v
python -m tracepilot.cli examples/incident.json --langgraph
```

The [README](../README.md) has optional Chromium, Jaeger, and concurrent API
checks. The [CPU baseline](benchmark.md) records model versions, fixture
metrics, and timings. The [architecture](architecture.md) describes
the application boundary and data handling.

## Optional local reasoning

With Ollama installed, start it with `OLLAMA_NO_CLOUD=1 ollama serve`.
In a second terminal, pull a public local model, then run the benchmark:

```bash
ollama pull qwen2.5:0.5b
python -m tracepilot.benchmark examples --local-model qwen2.5:0.5b
```

A CPU run on December 13, 2026 used Ollama 0.13.5 and the local
`qwen2.5:0.5b` model. Two of four synthetic cases were eligible for
generation and each returned three structurally valid hypotheses.
Two cases abstained at the evidence gate. The macro overlap of cited
supporting IDs with fixture relevance labels was 0.8333 across the two
cases with citations. This measures citation selection. An engineer must
review whether the evidence supports each claim.

## Use it with your own system

1. Export a redacted incident plus its supporting evidence, or configure the
   CLI with your service's log export, Prometheus query, Jaeger trace ID,
   and GitHub repository. See the [telemetry commands](../README.md#add-telemetry-to-a-replay).
2. Save representative incidents with human-labeled relevant evidence.
   Benchmark keyword search first, then compare local neural retrieval on
   the same fixtures. Review hypotheses and record correct, unsupported,
   and missed explanations before making quality claims.
3. Keep the service on loopback and control access to its SQLite file.
   A shared production deployment would require authentication, retention
   and backup policies, infrastructure ownership, and load testing with
   representative data. It is outside this local release.
