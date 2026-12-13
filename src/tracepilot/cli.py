"""Reproducible local investigation and retrieval evaluation."""
import argparse
from dataclasses import asdict
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from tracepilot.collection import collect
from tracepilot.domain import Evidence, Incident, Source
from tracepilot.investigation import investigate

def run_case(path, generate=None, **options):
    return run_replay(json.loads(Path(path).read_bytes()), generate, **options)


def run_replay(
    data, generate=None, *, prometheus=None, query=None, log_path=None, jaeger_path=None, jaeger=None, trace_id=None,
    github=None, github_repo=None, embed=None, rerank=None, workflow=None,
):
    raw=data["incident"]
    i=Incident(**{**raw,"started_at":datetime.fromisoformat(raw["started_at"])})
    evidence=tuple(Evidence(**{**r,"source":Source(r["source"]),"observed_at":datetime.fromisoformat(r["observed_at"])}) for r in data["evidence"])
    sources = {"fixture": lambda: evidence}
    if log_path is not None:
        from tracepilot.telemetry import log_export

        sources["logs"] = lambda: log_export(log_path)
    if prometheus is not None and query:
        sources["prometheus"] = lambda: prometheus.query_range(
            i.service, query, i.started_at - timedelta(minutes=30), i.started_at
        )
    if jaeger_path is not None:
        from tracepilot.integrations.jaeger import trace_evidence
        sources["jaeger"] = lambda: trace_evidence(json.loads(Path(jaeger_path).read_text()))
    if jaeger is not None and trace_id is not None:
        sources["jaeger_live"] = lambda: jaeger.trace(trace_id)
    if github is not None and github_repo is not None:
        owner, repo = github_repo
        sources["github"] = lambda: github.commits(
            owner, repo, i.service, i.started_at - timedelta(hours=24), i.started_at
        )
    collected = collect(sources)
    evidence = collected.evidence
    if workflow is not None:
        report, hypotheses = workflow(i, evidence)
    elif generate is None:
        report=investigate(i, evidence, embed=embed, rerank=rerank)
        hypotheses=()
    else:
        from tracepilot.reasoning import reason
        report,hypotheses=reason(i, evidence, generate, embed=embed, rerank=rerank)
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

def add_model_arguments(parser):
    parser.add_argument("--embedding-model-dir", type=Path)
    parser.add_argument("--reranker-model-dir", type=Path)


def retrieval_options(parser, args):
    if args.reranker_model_dir and not args.embedding_model_dir:
        parser.error("--reranker-model-dir requires --embedding-model-dir")
    if not args.embedding_model_dir:
        return {}
    from tracepilot.models import LocalModels
    try:
        models = LocalModels(args.embedding_model_dir, args.reranker_model_dir)
    except (ImportError, OSError, ValueError) as exc:
        parser.error(f"Unable to load local retrieval models: {exc}")
    return {
        "embed": models.embed,
        "rerank": models.rerank if args.reranker_model_dir else None,
    }


def repository_name(value):
    parts = value.split("/")
    if len(parts) != 2 or any(not part or part.strip() != part for part in parts):
        raise argparse.ArgumentTypeError("Expected OWNER/REPO")
    return tuple(parts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",type=Path)
    parser.add_argument("--local-model", help="Already installed Ollama model name")
    parser.add_argument("--prometheus-query", help="PromQL expression for the 30 minutes preceding the incident")
    parser.add_argument("--prometheus-port", type=int, default=9090)
    parser.add_argument("--logs-jsonl", type=Path, help="Read an application log export")
    trace_input = parser.add_mutually_exclusive_group()
    trace_input.add_argument("--jaeger-export", type=Path)
    trace_input.add_argument("--jaeger-trace-id", help="Read a single trace from local Jaeger v3")
    parser.add_argument("--jaeger-port", type=int, default=16686)
    parser.add_argument("--github-repo", type=repository_name, metavar="OWNER/REPO",
                        help="Read commits in the 24 hours preceding the incident")
    parser.add_argument("--langgraph", action="store_true", help="Use the optional local graph workflow")
    add_model_arguments(parser)
    args=parser.parse_args()
    retrieval = retrieval_options(parser, args)
    prometheus = None
    if args.prometheus_query:
        from tracepilot.integrations.prometheus import Prometheus
        prometheus = Prometheus(port=args.prometheus_port)
    jaeger = None
    if args.jaeger_trace_id:
        from tracepilot.integrations.jaeger import Jaeger
        jaeger = Jaeger(port=args.jaeger_port)
    github = None
    if args.github_repo:
        from tracepilot.integrations.github import GitHubAdapter
        from tracepilot.integrations.transport import GitHubTransport

        github = GitHubAdapter(GitHubTransport(token=os.getenv("TRACEPILOT_GITHUB_TOKEN")))
    generate=None
    if args.local_model:
        from tracepilot.integrations.ollama import Ollama
        generate=Ollama(args.local_model)
    workflow = None
    if args.langgraph:
        from tracepilot.workflow import build_workflow

        try:
            workflow = build_workflow(generate, **retrieval)
        except ImportError:
            parser.error("Install the graph extra to use --langgraph")
    result = run_case(
        args.case, generate, prometheus=prometheus, query=args.prometheus_query,
        log_path=args.logs_jsonl, jaeger_path=args.jaeger_export, jaeger=jaeger, trace_id=args.jaeger_trace_id,
        github=github, github_repo=args.github_repo,
        workflow=workflow, **retrieval,
    )
    print(json.dumps(result, default=str, indent=2))

if __name__=="__main__":
    main()
