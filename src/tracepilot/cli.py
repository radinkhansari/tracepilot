"""Reproducible local investigation and retrieval evaluation."""
import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
from tracepilot.domain import Evidence, Incident, Source
from tracepilot.investigation import investigate

def run_case(path):
    data=json.loads(Path(path).read_text())
    raw=data["incident"]
    i=Incident(**{**raw,"started_at":datetime.fromisoformat(raw["started_at"])})
    evidence=tuple(Evidence(**{**r,"source":Source(r["source"]),"observed_at":datetime.fromisoformat(r["observed_at"])}) for r in data["evidence"])
    report=investigate(i,evidence)
    result=asdict(report)
    if "relevant_ids" in data:
        gold=set(data["relevant_ids"])
        actual={e.id for e in report.evidence}
        result["evaluation"]={"recall":len(gold & actual)/len(gold) if gold else None,
                              "precision":len(gold & actual)/len(actual) if actual else None}
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",type=Path)
    args=parser.parse_args()
    print(json.dumps(run_case(args.case),default=str,indent=2))

if __name__=="__main__":
    main()
