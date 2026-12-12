"""Local HTTP interface; no external model or network required."""
from fastapi import FastAPI, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from tracepilot.store import ReportStore
import logging
import os
from pydantic import BaseModel, Field, AwareDatetime
from dataclasses import asdict
from tracepilot.domain import Incident, Evidence, Source
from tracepilot.investigation import investigate

logger = logging.getLogger(__name__)

app = FastAPI(title="TracePilot", version="0.1.0")

class IncidentInput(BaseModel):
    id: str = Field(min_length=1,max_length=128)
    service: str = Field(min_length=1,max_length=128)
    started_at: AwareDatetime
    symptoms: str = Field(min_length=1,max_length=4096)

class EvidenceInput(BaseModel):
    id: str = Field(min_length=1,max_length=256)
    source: Source
    service: str = Field(min_length=1,max_length=128)
    observed_at: AwareDatetime
    content: str = Field(min_length=1,max_length=16000)
    locator: str = Field(min_length=1,max_length=2048)

class InvestigationInput(BaseModel):
    incident: IncidentInput
    evidence: list[EvidenceInput] = Field(max_length=500)
    
def get_store():
    return ReportStore(os.getenv("TRACEPILOT_DB", "tracepilot.db"))

@app.get("/health")
def health():
    return {"status":"ok"}

@app.post("/investigations")
def investigation(body: InvestigationInput, store: ReportStore = Depends(get_store)):
    try:
        incident = Incident(**body.incident.model_dump())
        evidence = tuple(Evidence(**e.model_dump()) for e in body.evidence)
        if len({e.id for e in evidence}) != len(evidence):
            raise ValueError("Duplicate evidence IDs")
        report = jsonable_encoder(asdict(investigate(incident,evidence)))
        report["report_id"] = store.save(report)
        logger.info("investigation status=%s evidence_count=%d elapsed_ms=%.2f",
                    report["status"], len(report["evidence"]), report["elapsed_ms"])
        return report
    except ValueError as exc:
        raise HTTPException(422,detail=str(exc)) from exc

@app.get("/investigations/{report_id}")
def get_report(report_id: str, store: ReportStore = Depends(get_store)):
    report = store.get(report_id)
    if report is None:
        raise HTTPException(404, detail="Report not found")
    return {**report, "report_id": report_id}

@app.get("/", include_in_schema=False)
def dashboard():
    from pathlib import Path
    from fastapi.responses import HTMLResponse
    return HTMLResponse((Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8"))
