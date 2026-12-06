from functools import lru_cache
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import pandas as pd
import yaml

from trustchain.audit.hashchain import AuditChain
from trustchain.pipeline import DecisionPipeline
from trustchain.feedback.serving import ServingCalibration
from trustchain.evidence.uploads import extract_upload, MAX_BYTES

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

    @app.post("/documents/extract")
    def extract_document(file: UploadFile = File(...)) -> dict:
        try:
            return extract_upload(file.filename or "", file.file.read(MAX_BYTES + 1))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        finally:
            file.file.close()

    @lru_cache(maxsize=1)
    def pipeline() -> DecisionPipeline:
        return DecisionPipeline.from_project(root)

    @lru_cache(maxsize=1)
    def serving() -> ServingCalibration:
        settings = yaml.safe_load((root / "configs/config.yaml").read_text(encoding="utf-8"))
        return ServingCalibration(pipeline().bundle, settings.get("feedback", {}).get("min_samples", 100))

    def chain() -> AuditChain:
        settings = yaml.safe_load((root / "configs/config.yaml").read_text(encoding="utf-8"))
        path = audit_path if audit_path is not None else root / os.getenv(
            "AUDIT_CHAIN_PATH", settings["audit"]["chain_path"],
        )
        return AuditChain(path)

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
            base = pipeline()
            bundle, _ = serving().resolve(records())
            current = DecisionPipeline(bundle, base.rules, base.confidence_settings, base.llm)
            return current.evaluate_and_record(
                request.applicant, [doc.model_dump(mode="json", exclude_none=True) for doc in request.documents], chain(),
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/outcome", status_code=201)
    def outcome(request: Outcome) -> dict:
        log = chain()
        try:
            with log.lock:
                selected = [entry for entry in log.records() if entry.get("decision_id") == request.decision_id]
                if not any("decision" in entry for entry in selected):
                    raise HTTPException(404, "Decision not found")
                previous = [entry for entry in selected if entry.get("event") == "outcome"]
                if any(entry["default"] != request.default for entry in previous):
                    raise HTTPException(409, "A different repayment outcome is already recorded")
                if previous:
                    return previous[0]
                return log.append({
                    "event": "outcome", "decision_id": request.decision_id,
                    "default": request.default, "timestamp": datetime.now(timezone.utc).isoformat(),
                })
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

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

    @app.get("/attributions")
    def attributions() -> dict:
        decisions = {}
        outcomes = {}
        for entry in records():
            key = entry.get("decision_id")
            if "decision" in entry:
                decisions[key] = entry
            elif entry.get("event") == "outcome" and key in decisions:
                outcomes.setdefault(key, set()).add(entry.get("default"))
        rows = []
        unavailable = 0
        for key, values in outcomes.items():
            if len(values) != 1 or not values.issubset({0, 1}):
                unavailable += 1
                continue
            decision = decisions[key]
            snapshots = decision.get("attribution_by_outcome")
            if snapshots is None:
                unavailable += 1
                continue
            outcome = next(iter(values))
            attribution = snapshots.get(str(outcome))
            if attribution:
                rows.append({"decision_id": key, "decision": decision["decision"],
                             "default": outcome, **attribution})
        return {"errors": rows, "outcomes_recorded": len(outcomes), "unavailable": unavailable}

    @app.get("/metrics")
    def metrics() -> dict:
        data = pd.read_json(root / "artifacts/model/metrics.json", typ="series").to_dict()
        replay = root / "artifacts/reports/replay.csv"
        data["replay"] = pd.read_csv(replay).to_dict("records") if replay.is_file() else []
        _, data["serving_calibration"] = serving().resolve(records())
        return data

    @app.get("/metrics/chart/{chart}")
    def metric_chart(chart: Literal["reliability_diagram", "risk_coverage"]) -> FileResponse:
        return FileResponse(root / "artifacts/reports" / f"{chart}.png", media_type="image/png")

    return app


app = create_app()
