"""Evaluate a directory of labeled replay cases with macro averaging."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from tracepilot.cli import add_model_arguments, retrieval_options, run_replay
from tracepilot.evaluation import evaluate_ranking

def benchmark(directory, k=8, *, embed=None, rerank=None, generate=None):
    if not 1 <= k <= 8:
        raise ValueError("k must be 1–8 (replay retrieves eight items)")
    cases=[]
    for path in sorted(Path(directory).glob("*.json")):
        snapshot = path.read_bytes()
        data = json.loads(snapshot)
        if "relevant_ids" not in data:
            continue
        gold = data["relevant_ids"]
        evidence_ids = {item["id"] for item in data["evidence"]}
        if not isinstance(gold, list) or any(not isinstance(key, str) or key not in evidence_ids for key in gold):
            raise ValueError(f"{path.name}: relevant_ids must identify evidence in this case")
        result=run_replay(data, generate, embed=embed, rerank=rerank)
        metrics=evaluate_ranking([e["id"] for e in result["evidence"]],gold,k)
        case = {
            "case": path.name,
            "fixture_sha256": sha256(snapshot).hexdigest(),
            "ranked_ids": [item["id"] for item in result["evidence"][:k]],
            **metrics,
            "status": result["status"],
        }
        if generate is not None:
            support = {key for hypothesis in result["hypotheses"] for key in hypothesis["supporting_ids"]}
            case["reasoning"] = {
                "generation_allowed": result["status"] != "insufficient_evidence",
                "validated_hypotheses": len(result["hypotheses"]),
                "supporting_ids": sorted(support),
                "support_label_precision": len(support.intersection(gold)) / len(support) if support else None,
            }
        cases.append(case)
    if not cases:
        raise ValueError("No labeled cases")
    averages={}
    for key in ("precision_at_k","recall_at_k","mrr","ndcg"):
        values=[c[key] for c in cases if c[key] is not None]
        averages[key]=mean(values) if values else None
    backend = "keyword"
    if embed is not None:
        backend = "hybrid_reranked" if rerank is not None else "hybrid"
    report = {"cases": cases, "macro": averages, "k": k, "backend": backend}
    if generate is not None:
        reasoning = [case["reasoning"] for case in cases]
        eligible = sum(case["generation_allowed"] for case in reasoning)
        returned = sum(case["validated_hypotheses"] > 0 for case in reasoning)
        precision = [case["support_label_precision"] for case in reasoning
                     if case["support_label_precision"] is not None]
        report["reasoning"] = {
            "eligible_cases": eligible,
            "cases_with_validated_hypotheses": returned,
            "generation_coverage": returned / eligible if eligible else None,
            "macro_support_label_precision": mean(precision) if precision else None,
        }
    return report


def compare_baseline(baseline, candidate):
    """Compute differences only for identical benchmark cases and cutoffs."""
    def identity(report):
        return {case["case"]: case["fixture_sha256"] for case in report["cases"]}

    if baseline["k"] != candidate["k"] or identity(baseline) != identity(candidate):
        raise ValueError("Baseline and candidate must use the same cutoff and fixture snapshots")
    delta = {}
    for metric, value in candidate["macro"].items():
        previous = baseline["macro"][metric]
        delta[metric] = value - previous if value is not None and previous is not None else None
    return {"baseline_backend": baseline["backend"], "macro_delta": delta}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory")
    p.add_argument("--k",type=int,default=8)
    p.add_argument("--baseline", type=Path, help="Compare to a saved benchmark JSON report")
    p.add_argument("--local-model", help="Evaluate hypotheses using an installed local Ollama model")
    add_model_arguments(p)
    a=p.parse_args()
    if not 1<=a.k<=8:
        p.error("k must be 1–8 (replay retrieves eight items)")
    generate = None
    if a.local_model:
        from tracepilot.integrations.ollama import Ollama

        try:
            generate = Ollama(a.local_model)
        except ValueError as exc:
            p.error(str(exc))
    report = benchmark(a.directory, a.k, generate=generate, **retrieval_options(p, a))
    if generate is not None:
        report["reasoning"]["model"] = generate.model
    if a.baseline:
        try:
            baseline = json.loads(a.baseline.read_bytes())
            report["comparison"] = compare_baseline(baseline, report)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            p.error(f"Invalid baseline: {exc}")
    print(json.dumps(report, indent=2))
