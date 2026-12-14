# TracePilot architecture

TracePilot is a local incident triage tool. It ranks evidence for an engineer
to review and can optionally propose cited hypotheses.

## Data flow

1. The CLI reads a replay file and can add application log exports, GitHub
   commits, Prometheus metrics, and Jaeger spans. The API accepts evidence
   submitted in the request. Adapters normalize records into immutable
   evidence with IDs, sources, timestamps, service names, and locators.
2. Collection deduplicates matching evidence and flags failures by source.
   Investigation filters by service and incident time before ranking. Keyword
   search is the default. A local embedding model can add a semantic ranking,
   and an optional cross-encoder can rerank the combined candidates.
3. The workflow returns the ranked evidence. When an Ollama model is configured
   and enough source types are present, it can propose hypotheses. Each
   hypothesis must cite evidence in the ranked report. The optional LangGraph
   implementation runs these steps in process with LangSmith tracing disabled.
4. The API writes the report to SQLite and returns its ID. The dashboard submits
   investigations and reopens saved reports. The CLI writes JSON to stdout.

## Operational boundaries

- The API runs investigations synchronously. Keep it on loopback for a
  single-user workflow. It has no public deployment authentication.
- Application logs, traces, and repository text are untrusted inputs. The
  model gets bounded text and has no operational tools. The dashboard renders
  submitted evidence as text. Review all citations before acting.
- Reports can store raw evidence text. Remove credentials or personal data
  from input before submitting it. Use a local-only Ollama server if enabling
  a model and control access to the SQLite file.
- GitHub reads one bounded page for the selected repository and time window.
  Prometheus and Jaeger use loopback transports. Connection failures can leave
  a report with partial evidence.
- Health checks distinguish process liveness from SQLite initialization.
  Handler timing and the concurrent load check report local performance.

## Verification

The bundled replay cases are synthetic. Benchmarks track rankings, input hashes,
and supporting-label overlap. Claim correctness and generalization require
review on representative incidents. See the [measured baseline](benchmark.md)
and [local test instructions](../README.md#local-development).
