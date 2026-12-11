"""Local HTTP interface; no external model or network required."""
from fastapi import FastAPI
from pydantic import BaseModel, Field, AwareDatetime
from dataclasses import asdict
from tracepilot.domain import Incident, Evidence, Source
from tracepilot.investigation import investigate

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
    
@app.get("/health")
def health():
    return {"status":"ok"}

@app.post("/investigations")
def investigation(body: InvestigationInput):
    from fastapi import HTTPException
    try:
        incident = Incident(**body.incident.model_dump())
        evidence = tuple(Evidence(**e.model_dump()) for e in body.evidence)
        if len({e.id for e in evidence}) != len(evidence):
            raise ValueError("Duplicate evidence IDs")
        return asdict(investigate(incident,evidence))
    except ValueError as exc:
        raise HTTPException(422,detail=str(exc)) from exc
