from functools import lru_cache
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import pandas as pd
import yaml

from trustchain.audit.hashchain import AuditChain
from trustchain.pipeline import DecisionPipeline

ROOT = Path(__file__).resolve().parents[1]


class Document(BaseModel):
    doc_id: str = Field(min_length=1)
    doc_type: str
    doc_date: date | None = None
    source_reliability: float | None = Field(default=None, ge=0, le=1)
    text: str


class Application(BaseModel):
    applicant: dict
    documents: list[Document]


class Outcome(BaseModel):
    decision_id: str
    default: Literal[0, 1]


def create_app(root: Path = ROOT, audit_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="TrustChain")

    @lru_cache(maxsize=1)
    def pipeline() -> DecisionPipeline:
        return DecisionPipeline.from_project(root)

    def chain() -> AuditChain:
        settings = yaml.safe_load((root / "configs/config.yaml").read_text(encoding="utf-8"))
        return AuditChain(audit_path if audit_path is not None else root / settings["audit"]["chain_path"])

    def records() -> list[dict]:
        try:
            return chain().records()
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/decide")
    def decide(request: Application) -> dict:
        ids = [doc.doc_id for doc in request.documents]
        if len(ids) != len(set(ids)):
            raise HTTPException(422, "Document IDs must be unique")
        try:
            return pipeline().evaluate_and_record(
                request.applicant, [doc.model_dump(mode="json", exclude_none=True) for doc in request.documents], chain(),
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/outcome", status_code=201)
    def outcome(request: Outcome) -> dict:
        if not any(entry.get("decision_id") == request.decision_id and "decision" in entry for entry in records()):
            raise HTTPException(404, "Decision not found")
        return chain().append({
            "event": "outcome", "decision_id": request.decision_id,
            "default": request.default, "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    @app.get("/audit/{decision_id}")
    def audit(decision_id: str) -> dict:
        selected = [entry for entry in records() if entry.get("decision_id") == decision_id]
        decision = next((entry for entry in selected if "decision" in entry), None)
        if decision is None:
            raise HTTPException(404, "Decision not found")
        return {"trace": decision, "outcomes": [entry for entry in selected if entry.get("event") == "outcome"]}

    @app.get("/verify-chain")
    def verify_chain() -> dict:
        valid, broken_at = chain().verify()
        return {"valid": valid, "broken_at": broken_at}

    @app.get("/metrics")
    def metrics() -> dict:
        data = pd.read_json(root / "artifacts/model/metrics.json", typ="series").to_dict()
        replay = root / "artifacts/reports/replay.csv"
        data["replay"] = pd.read_csv(replay).to_dict("records") if replay.is_file() else []
        return data

    @app.get("/metrics/chart/{chart}")
    def metric_chart(chart: Literal["reliability_diagram", "risk_coverage"]) -> FileResponse:
        return FileResponse(root / "artifacts/reports" / f"{chart}.png", media_type="image/png")

    return app


app = create_app()
