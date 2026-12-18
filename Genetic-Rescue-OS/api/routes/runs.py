import hashlib
import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pymongo.errors import DuplicateKeyError

from api.routes.cases import open_case, owned
from api.routes.files import get_pair, receipts
from api.schemas.analysis import MODULES, AnalysisRun, RunRequest, Snapshot
from api.services.catalog import catalog
from api.services.guest import DB, Guest
from shared.contracts import AnalysisResult, FileReference, Identifier, Module

router = APIRouter(tags=["runs"])


@router.get("/datasets")
def datasets(request: Request, db: DB, guest: Guest, caseId: Identifier | None = None):
    case = open_case(caseId, db, guest) if caseId else None
    entries, warnings = catalog(db, request.app.state.settings.data_dir, case)
    return {"items": [item.model_dump(exclude={"file"}) for item in entries.values()],
            "warnings": warnings}


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


@router.post("/cases/{case_id}/runs", status_code=202)
def enqueue(case_id: Identifier, payload: RunRequest, request: Request, db: DB, guest: Guest,
            idempotency_key: Annotated[Identifier | None, Header()] = None):
    case = open_case(case_id, db, guest)
    files = get_pair(db, guest, case_id, payload.pairId)
    selected = []
    if payload.datasetIds:
        entries, _ = catalog(db, request.app.state.settings.data_dir, case)
        for key in payload.datasetIds:
            item = entries.get(key)
            if not item or item.status != "available":
                raise HTTPException(409, f"Dataset {key} is missing or incompatible. Review the selection.")
            selected.append(item)
    warnings = ["File receipt does not establish scientific validity."]
    if not selected:
        warnings.append("No compatible regional package selected.")
    if any(item.synthetic for item in selected):
        warnings.append("Includes synthetic data. Scientific verdict is unevaluated.")
    snap = Snapshot(case=case, files=receipts(files), datasets=selected, parameters=payload.parameters)
    digest = fingerprint(snap.model_dump(mode="json"))
    if payload.expectedFingerprint and payload.expectedFingerprint != digest:
        raise HTTPException(409, "Case details or package versions changed. Review inputs in Genome.")
    # Reuse the unique runId index. Every request key is scoped to a guest and case.
    run_id = fingerprint([guest.ownerId, case_id, idempotency_key or digest])[:32]
    inputs = [FileReference(artifactId=f.artifactId, path=f.path, sizeBytes=f.sizeBytes,
                            sha256=f.sha256, mediaType="text/plain",
                            metadata={"role": f.role, "source": f.source}) for f in files]
    run = AnalysisRun(runId=run_id, ownerId=guest.ownerId, caseId=case_id, expiresAt=guest.expiresAt,
                      snapshot=snap, fingerprint=digest, inputs=inputs, warnings=warnings)
    document = run.model_dump()
    document["snapshot"] = snap.model_dump(mode="json")
    try:
        db.analysisRuns.insert_one(document)
    except DuplicateKeyError:
        prior = find_run(db, guest, run_id)
        if prior["fingerprint"] != digest:
            raise HTTPException(409, "Inputs changed. Submit a new request key.") from None
    return {"runId": run_id}


def find_run(db, guest, run_id):
    row = db.analysisRuns.find_one({**owned(guest.ownerId), "runId": run_id}, {"_id": 0})
    if not row:
        raise HTTPException(404, "Run not found.")
    return row


def summary(row):
    warnings = list(row["warnings"])
    now = datetime.now(UTC)
    if row["state"] == "queued" and (now - row["createdAt"]).total_seconds() >= 5:
        warnings.append("Waiting for a worker. Check that python -m worker is running.")
    if row["state"] == "running" and row["leaseUntil"] <= now:
        warnings.append("Worker lease expired. Waiting for recovery.")
    for item in row["results"].values():
        warnings.extend(item["warnings"] + item["errors"])
    public = {key: row[key] for key in ("runId", "caseId", "state", "createdAt", "verdict", "fingerprint")}
    public["warnings"] = list(dict.fromkeys(warnings))
    public["modules"] = {name: result["state"] for name, result in row["results"].items()}
    return public


@router.get("/cases/{case_id}/runs")
def history(case_id: Identifier, db: DB, guest: Guest):
    open_case(case_id, db, guest)
    rows = db.analysisRuns.find({**owned(guest.ownerId), "caseId": case_id},
                                {"inputs": 0, "snapshot": 0}).sort("createdAt", -1)
    return [summary(row) for row in rows]


@router.get("/runs/{run_id}")
def status(run_id: Identifier, db: DB, guest: Guest):
    row = find_run(db, guest, run_id)
    snapshot = Snapshot.model_validate(row["snapshot"])
    return {**summary(row), "snapshot": snapshot.model_dump(exclude={"datasets": {"__all__": {"file"}}})}


@router.get("/runs/{run_id}/results")
def results(run_id: Identifier, db: DB, guest: Guest, module: Module | None = None,
            page: int = Query(1, ge=1), pageSize: int = Query(10, ge=1, le=100)):
    row = find_run(db, guest, run_id)
    items = [AnalysisResult.model_validate(row["results"][name]) for name in MODULES
             if name in row["results"] and (not module or name == module)]
    start = (page - 1) * pageSize
    return {"runId": run_id, "page": page, "pageSize": pageSize, "total": len(items),
            "items": items[start:start + pageSize]}
