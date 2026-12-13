"""Local HTTP interface; no external model or network required."""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from tracepilot.store import ReportStore
import logging
import os
import sqlite3
from pydantic import BaseModel, Field, AwareDatetime
from dataclasses import asdict
from time import perf_counter
from tracepilot.domain import Incident, Evidence, Source
from tracepilot.investigation import investigate

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    embedding_path = os.getenv("TRACEPILOT_EMBEDDING_MODEL_DIR")
    reranking_path = os.getenv("TRACEPILOT_RERANKER_MODEL_DIR")
    if reranking_path and not embedding_path:
        raise ValueError("TRACEPILOT_RERANKER_MODEL_DIR requires TRACEPILOT_EMBEDDING_MODEL_DIR")
    app.state.retrieval = {}
    app.state.generate = None
    model_name = os.getenv("TRACEPILOT_OLLAMA_MODEL")
    if model_name:
        from tracepilot.integrations.ollama import Ollama

        app.state.generate = Ollama(model_name)
    if embedding_path:
        from tracepilot.models import LocalModels

        models = LocalModels(embedding_path, reranking_path)
        app.state.retrieval = {
            "embed": models.embed,
            "rerank": models.rerank if reranking_path else None,
        }
    app.state.workflow = None
    if os.getenv("TRACEPILOT_LANGGRAPH") == "1":
        from tracepilot.workflow import build_workflow

        app.state.workflow = build_workflow(app.state.generate, **app.state.retrieval)
    try:
        yield
    finally:
        app.state.retrieval = {}
        app.state.generate = None
        app.state.workflow = None


app = FastAPI(title="TracePilot", version="0.1.0", lifespan=lifespan)

@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, exc: RequestValidationError):
    errors = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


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

@app.get("/ready")
def readiness():
    try:
        get_store()
    except sqlite3.Error as exc:
        logger.warning("report storage unavailable: error_type=%s", type(exc).__name__)
        raise HTTPException(503, detail="Report storage unavailable") from exc
    return {"status": "ready"}


@app.post("/investigations")
def investigation(
    body: InvestigationInput, request: Request, response: Response,
    store: ReportStore = Depends(get_store),
):
    started = perf_counter()
    try:
        incident = Incident(**body.incident.model_dump())
        evidence = tuple(Evidence(**e.model_dump()) for e in body.evidence)
        if len({e.id for e in evidence}) != len(evidence):
            raise ValueError("Duplicate evidence IDs")
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    try:
        options = request.app.state.retrieval
        generate = request.app.state.generate
        workflow = request.app.state.workflow
        hypotheses = ()
        if workflow is not None:
            investigation_report, hypotheses = workflow(incident, evidence)
        elif generate is not None:
            from tracepilot.reasoning import reason

            investigation_report, hypotheses = reason(incident, evidence, generate, **options)
        else:
            investigation_report = investigate(incident, evidence, **options)
        payload = asdict(investigation_report)
        if generate is not None:
            payload["hypotheses"] = [asdict(hypothesis) for hypothesis in hypotheses]
        report = jsonable_encoder(payload)
        save_started = perf_counter()
        report["report_id"] = store.save(report)
        finished = perf_counter()
        storage_ms = (finished - save_started) * 1000
        total_ms = (finished - started) * 1000
        ranking_ms = report["elapsed_ms"]
        response.headers["Server-Timing"] = (
            f"ranking;dur={ranking_ms:.2f}, storage;dur={storage_ms:.2f}, handler;dur={total_ms:.2f}"
        )
        logger.info(
            "investigation status=%s evidence_count=%d elapsed_ms=%.2f storage_ms=%.2f handler_ms=%.2f",
            report["status"], len(report["evidence"]), ranking_ms, storage_ms, total_ms,
        )
        return report
    except ValueError as exc:
        logger.error("investigation failed: error_type=%s", type(exc).__name__)
        raise HTTPException(500, detail="Investigation failed") from exc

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
