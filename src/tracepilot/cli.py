"""Reproducible local investigation and retrieval evaluation."""
import argparse
from dataclasses import asdict
from datetime import datetime, timedelta
import json
from pathlib import Path
from tracepilot.collection import collect
from tracepilot.domain import Evidence, Incident, Source
from tracepilot.investigation import investigate

def run_case(path, generate=None, *, prometheus=None, query=None, jaeger_path=None):
    data=json.loads(Path(path).read_text())
    raw=data["incident"]
    i=Incident(**{**raw,"started_at":datetime.fromisoformat(raw["started_at"])})
    evidence=tuple(Evidence(**{**r,"source":Source(r["source"]),"observed_at":datetime.fromisoformat(r["observed_at"])}) for r in data["evidence"])
    sources = {"fixture": lambda: evidence}
    if prometheus is not None and query:
        sources["prometheus"] = lambda: prometheus.query_range(
            i.service, query, i.started_at - timedelta(minutes=30), i.started_at
        )
    if jaeger_path is not None:
        from tracepilot.integrations.jaeger import trace_evidence
        sources["jaeger"] = lambda: trace_evidence(json.loads(Path(jaeger_path).read_text()))
    collected = collect(sources)
    evidence = collected.evidence
    if generate is None:
        report=investigate(i,evidence)
        hypotheses=()
    else:
        from tracepilot.reasoning import reason
        report,hypotheses=reason(i,evidence,generate)
    result=asdict(report)
    result["hypotheses"]=[asdict(h) for h in hypotheses]
    if collected.errors:
        result["source_errors"] = collected.errors
    if "relevant_ids" in data and len(sources) == 1:
        gold=set(data["relevant_ids"])
        actual={e.id for e in report.evidence}
        result["evaluation"]={"recall":len(gold & actual)/len(gold) if gold else None,
                              "precision":len(gold & actual)/len(actual) if actual else None}
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",type=Path)
    parser.add_argument("--local-model", help="Already installed Ollama model name")
    parser.add_argument("--prometheus-query", help="PromQL expression for the 30 minutes preceding the incident")
    parser.add_argument("--prometheus-port", type=int, default=9090)
    parser.add_argument("--jaeger-export", type=Path)
    args=parser.parse_args()
    prometheus = None
    if args.prometheus_query:
        from tracepilot.integrations.prometheus import Prometheus
        prometheus = Prometheus(port=args.prometheus_port)
    generate=None
    if args.local_model:
        from tracepilot.integrations.ollama import Ollama
        generate=Ollama(args.local_model)
    print(json.dumps(run_case(args.case,generate,prometheus=prometheus,query=args.prometheus_query,jaeger_path=args.jaeger_export),default=str,indent=2))

if __name__=="__main__":
    main()
