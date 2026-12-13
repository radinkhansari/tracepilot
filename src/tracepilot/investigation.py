"""Bounded, offline evidence triage; no claim of causal proof."""
from dataclasses import dataclass
from datetime import timedelta
from time import perf_counter
from tracepilot.domain import Evidence, Incident, Source
from tracepilot.retrieval import bm25, fuse
from tracepilot.hybrid import hybrid_search

@dataclass(frozen=True)
class Report:
    status: str
    evidence: tuple[Evidence, ...]
    observations: tuple[str, ...]
    elapsed_ms: float

def investigate(incident: Incident, evidence: tuple[Evidence, ...], k=8, *, embed=None, rerank=None):
    start = perf_counter()
    window = tuple(e for e in evidence if e.service == incident.service and
                   incident.started_at-timedelta(hours=24) <= e.observed_at <= incident.started_at+timedelta(hours=1))
    query = f"{incident.service} {incident.symptoms}"
    if embed is not None:
        ids = hybrid_search(query, window, embed, rerank, k)
    else:
        telemetry = tuple(e for e in window if e.source in (Source.LOG, Source.METRIC, Source.TRACE))
        changes = tuple(e for e in window if e.source in (Source.GITHUB, Source.RUNBOOK))
        ranks = ([key for key, _ in bm25(query, group, k)] for group in (window, telemetry, changes))
        ids = fuse(*ranks, k=k)
    lookup = {e.id:e for e in window}
    selected = tuple(lookup[key] for key in ids)
    sources = {e.source for e in selected}
    status = "review_required" if len(sources)>=2 else "insufficient_evidence"
    observations = tuple(f"{e.source.value}: {e.content[:350]} [{e.id}]" for e in selected)
    return Report(status, selected, observations, (perf_counter()-start)*1000)
