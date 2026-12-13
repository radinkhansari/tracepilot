"""Evaluate a directory of labeled replay cases with macro averaging."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from tracepilot.cli import add_model_arguments, retrieval_options, run_replay
from tracepilot.evaluation import evaluate_ranking

def benchmark(directory, k=8, *, embed=None, rerank=None):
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
        result=run_replay(data, embed=embed, rerank=rerank)
        metrics=evaluate_ranking([e["id"] for e in result["evidence"]],gold,k)
        cases.append({
            "case": path.name,
            "fixture_sha256": sha256(snapshot).hexdigest(),
            "ranked_ids": [item["id"] for item in result["evidence"][:k]],
            **metrics,
            "status": result["status"],
        })
    if not cases:
        raise ValueError("No labeled cases")
    averages={}
    for key in ("precision_at_k","recall_at_k","mrr","ndcg"):
        values=[c[key] for c in cases if c[key] is not None]
        averages[key]=mean(values) if values else None
    backend = "keyword"
    if embed is not None:
        backend = "hybrid_reranked" if rerank is not None else "hybrid"
    return {"cases": cases, "macro": averages, "k": k, "backend": backend}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory")
    p.add_argument("--k",type=int,default=8)
    add_model_arguments(p)
    a=p.parse_args()
    if not 1<=a.k<=8:
        p.error("k must be 1–8 (replay retrieves eight items)")
    print(json.dumps(benchmark(a.directory,a.k,**retrieval_options(p, a)),indent=2))
