"""Reproducible local investigation and retrieval evaluation."""
import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
from tracepilot.domain import Evidence, Incident, Source
from tracepilot.investigation import investigate

def run_case(path, generate=None):
    data=json.loads(Path(path).read_text())
    raw=data["incident"]
    i=Incident(**{**raw,"started_at":datetime.fromisoformat(raw["started_at"])})
    evidence=tuple(Evidence(**{**r,"source":Source(r["source"]),"observed_at":datetime.fromisoformat(r["observed_at"])}) for r in data["evidence"])
    if generate is None:
        report=investigate(i,evidence)
        hypotheses=()
    else:
        from tracepilot.reasoning import reason
        report,hypotheses=reason(i,evidence,generate)
    result=asdict(report)
    result["hypotheses"]=[asdict(h) for h in hypotheses]
    if "relevant_ids" in data:
        gold=set(data["relevant_ids"])
        actual={e.id for e in report.evidence}
        result["evaluation"]={"recall":len(gold & actual)/len(gold) if gold else None,
                              "precision":len(gold & actual)/len(actual) if actual else None}
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",type=Path)
    parser.add_argument("--local-model", help="Already installed Ollama model name")
    args=parser.parse_args()
    generate=None
    if args.local_model:
        from tracepilot.integrations.ollama import Ollama
        generate=Ollama(args.local_model)
    print(json.dumps(run_case(args.case,generate),default=str,indent=2))

if __name__=="__main__":
    main()
