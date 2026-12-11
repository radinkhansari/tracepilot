"""Evaluate a directory of labeled replay cases with macro averaging."""
import argparse
import json
from pathlib import Path
from statistics import mean
from tracepilot.cli import run_case
from tracepilot.evaluation import evaluate_ranking

def benchmark(directory, k=8):
    cases=[]
    for path in sorted(Path(directory).glob("*.json")):
        data=json.loads(path.read_text())
        if "relevant_ids" not in data:
            continue
        result=run_case(path)
        metrics=evaluate_ranking([e["id"] for e in result["evidence"]],data["relevant_ids"],k)
        cases.append({"case":path.name,**metrics,"status":result["status"]})
    if not cases:
        raise ValueError("No labeled cases")
    averages={}
    for key in ("precision_at_k","recall_at_k","mrr","ndcg"):
        values=[c[key] for c in cases if c[key] is not None]
        averages[key]=mean(values) if values else None
    return {"cases":cases,"macro":averages,"k":k}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory")
    p.add_argument("--k",type=int,default=8)
    a=p.parse_args()
    if not 1<=a.k<=8:
        p.error("k must be 1–8 (replay retrieves eight items)")
    print(json.dumps(benchmark(a.directory,a.k),indent=2))
