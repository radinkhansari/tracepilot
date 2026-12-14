# TracePilot
Evidence-driven incident investigation for software systems.

TracePilot ranks telemetry, GitHub changes, and operational notes for incident review. An optional local model proposes hypotheses with evidence citations.

## Status
The CLI, REST API, and dashboard run locally with optional models and LangGraph. See the [local handoff](docs/handoff.md) for setup and verification, and the [architecture](docs/architecture.md) for system boundaries.

## Local development
Use Python 3.12 or newer. To run the API and optional graph tests locally:

```bash
python -m pip install -e '.[api,graph]'
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Offline demo
Run `PYTHONPATH=src python -m tracepilot.cli examples/incident.json`.
The bundled synthetic fixture demonstrates evidence correlation and retrieval
precision/recall. It does not establish real-world root-cause accuracy.
The default replay runs without API keys, model downloads or paid services.

## Local REST API
Install the free dependencies with `python -m pip install -e '.[api]'`.
Start `uvicorn tracepilot.api:app --host 127.0.0.1 --port 8000`.
Open http://127.0.0.1:8000/docs to submit an incident and inspect evidence.
The service is intended for local development, not public deployment.
Use `GET /health` to check process liveness and `GET /ready` to check
whether the server can open and initialize its SQLite report store.
Successful investigation responses include a `Server-Timing` header for
ranking, report persistence, and the handler total. The total includes
configured local inference when called. It excludes request parsing,
dependency initialization, and network time.

## Optional local neural retrieval
Install `python -m pip install -e '.[ml]'` and provision compatible
SentenceTransformer and optionally CrossEncoder model directories on your
own machine (for example BGE embedding and reranker models). No hosted
inference is used. Models are loaded on CPU from local files only.
```bash
PYTHONPATH=src python -m tracepilot.cli examples/incident.json \
  --embedding-model-dir /path/to/embedding --reranker-model-dir /path/to/reranker
```
Omit the reranker flag to use embeddings without a cross-encoder. The API
and CLI default to keyword retrieval. To enable local models for the API and
dashboard, set `TRACEPILOT_EMBEDDING_MODEL_DIR` and optionally
`TRACEPILOT_RERANKER_MODEL_DIR` before starting Uvicorn. Each server process
loads its models at startup. Model wiring is tested with stubs.

## Optional local LLM
Start Ollama in local-only mode with `OLLAMA_NO_CLOUD=1 ollama serve`
or [disable cloud features in its server configuration](https://docs.ollama.com/faq#how-do-i-disable-ollama-cloud-features).
Use a model already installed on your machine. TracePilot rejects explicit
cloud model tags, while the Ollama server setting controls whether the
daemon can forward requests.
`PYTHONPATH=src python -m tracepilot.cli examples/incident.json --local-model YOUR_MODEL`.
Set `TRACEPILOT_OLLAMA_MODEL` before starting Uvicorn to enable hypotheses
in API and dashboard reports. The application sends a bounded evidence prompt and a JSON schema to
localhost. It validates the returned citations against the report. Review
whether the evidence supports each tentative hypothesis before acting.

## Retrieval evaluation
Run `PYTHONPATH=src python -m tracepilot.benchmark examples`.
Reports macro Precision@K, Recall@K, MRR and NDCG for labeled replay JSON
cases. Run again with the same cutoff and the optional model-directory flags
to compare keyword and neural rankings on identical labels. These synthetic
cases measure fixture retrieval quality. Each report records the retrieval
backend, fixture SHA-256 digests, and ranked evidence IDs so results can be
compared against the same input bytes. Record the model revision separately
when comparing local weights. Save a baseline with
`PYTHONPATH=src python -m tracepilot.benchmark examples > baseline.json`,
then pass `--baseline baseline.json` to get changes in the macro metrics.
Comparison requires the same fixture hashes and cutoff. See the
[measured CPU baseline](docs/benchmark.md) for model revisions and results.

Pass `--local-model YOUR_MODEL` to evaluate optional Ollama hypotheses as
well. The report counts eligible cases, cases with validated output, and
overlap between supporting citations and fixture relevance labels.
An eligible case with no validated output may reflect abstention, invalid
output, or an unavailable model. Label overlap measures citation selection.
Judging whether the cited evidence supports a specific claim requires review.

### Add telemetry to a replay
Pass `--logs-jsonl PATH` to add a local UTF-8 log export, with one JSON
object per line containing `timestamp`, `service`, and `message`.
The timestamp must include a time zone. Exports are limited to 4 MB.

Pass `--prometheus-query 'up'` to read the 30 minutes preceding the incident
from a local Prometheus server (port 9090 by default). Use a service-specific
PromQL selector when your server monitors multiple services.
Pass `--jaeger-export PATH` to include spans from a local Jaeger JSON export,
or `--jaeger-trace-id TRACE_ID` to fetch one trace using the
[Jaeger v3 query API](https://www.jaegertracing.io/docs/latest/architecture/apis/)
on localhost (port 16686 by default).
The report includes source error types when an optional input fails.
Fixture metrics are omitted when extra evidence sources are requested.

Pass `--github-repo OWNER/REPO` to fetch commit messages and links from the
preceding 24 hours. Use a repository associated with the incident's service.
Public repositories work without authentication, subject to GitHub rate limits.
Set `TRACEPILOT_GITHUB_TOKEN` in the process environment if a read-only token
is needed. A commit's timestamp does not establish when it was deployed.

## Optional LangGraph workflow

Install `python -m pip install -e '.[graph]'` and add `--langgraph` to the
replay command. The local graph ranks evidence first, then calls the optional
Ollama model only when enough source types are available for review. It uses
the same citation validation as the default CLI. The graph runs in process
and disables LangSmith tracing during execution.

For the API and dashboard, install both extras with
`python -m pip install -e '.[api,graph]'` and start Uvicorn with
`TRACEPILOT_LANGGRAPH=1`. The server compiles one graph per process.
Set `TRACEPILOT_OLLAMA_MODEL` separately to enable hypothesis generation.

## Local concurrent API check

In one terminal, start a dedicated server with a fresh database path:

```bash
TRACEPILOT_DB=/tmp/tracepilot-load.db uvicorn tracepilot.api:app --host 127.0.0.1 --port 8001
```

In another terminal, run:

```bash
PYTHONPATH=src python -m tracepilot.loadcheck examples/incident.json --port 8001 --requests 100 --workers 8
```

Each round trip submits an investigation, verifies the saved report, and
records latency. The check fails on request errors, mismatched reports, or
duplicate report IDs. It leaves the submitted reports in the dedicated
database. Results describe the local machine and selected fixture.

## Local dashboard smoke test

With the API dependencies installed, install Playwright and its browser once:

```bash
python -m pip install playwright
python -m playwright install chromium
TRACEPILOT_BROWSER_TEST=1 PYTHONPATH=src python -m unittest discover -s tests -p test_dashboard_browser.py -v
```

Set `TRACEPILOT_CHROMIUM_PATH` to use an existing Chromium executable.
The test starts its own loopback server and temporary SQLite database.
It submits an incident, reloads its saved report, and checks the missing-report
error.

To test against a Jaeger v2 binary, run
`TRACEPILOT_JAEGER_BINARY=/path/to/jaeger PYTHONPATH=src python -m unittest discover -s tests -p test_jaeger_live.py -v`.
The test launches a loopback-only, in-memory instance and submits one
synthetic span before verifying that TracePilot can read it.
