"""One MongoDB document per run. All progress writes are fenced by claim and expiry."""
import json
import logging
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from time import perf_counter
from uuid import uuid4

from pymongo import ReturnDocument

from api.config.settings import ROOT
from api.schemas.analysis import MODULES, Snapshot
from api.services.storage import private_path
from shared.contracts import AnalysisContext, AnalysisResult

log = logging.getLogger(__name__)


def now():
    return datetime.now(UTC)


def purge_expired_inputs(db, settings):
    """Clean only generated guest uploads after access and snapshot expiry."""
    expired = {"expiresAt": {"$lte": now()}, "pairId": {"$exists": True}}
    for row in db.artifacts.find(expired).limit(100):
        expected = f"uploads/{row['caseId']}/{row['artifactId']}.fasta"
        if row.get("path") != expected or not re.fullmatch(r"uploads/[0-9a-f]{32}/[0-9a-f]{32}\.fasta", expected):
            continue
        try:
            private_path(settings.storage_dir, expected).unlink(missing_ok=True)
        except (ValueError, OSError):
            log.warning("Could not remove an expired private upload")
            continue
        db.artifacts.delete_one({"_id": row["_id"], **expired})


def claim(db, settings, worker_id):
    clock = now()
    active = {"expiresAt": {"$gt": clock}}
    stale = {"state": "running", "leaseUntil": {"$lte": clock}}
    db.analysisRuns.update_many(
        {**active, **stale, "attempts": {"$gte": settings.worker_max_attempts}},
        {"$set": {"state": "failed", "leaseUntil": None},
         "$addToSet": {"warnings": "Worker recovery limit reached. Saved module outputs retained."}},
    )
    return db.analysisRuns.find_one_and_update(
        {**active, "attempts": {"$lt": settings.worker_max_attempts},
         "$or": [{"state": "queued"}, stale]},
        {"$set": {"state": "running", "workerId": worker_id, "claimId": uuid4().hex,
                  "leaseUntil": clock + timedelta(seconds=settings.worker_timeout_seconds + 10)},
         "$inc": {"attempts": 1}},
        sort=[("createdAt", 1)], return_document=ReturnDocument.AFTER,
    )


def commit(db, run, changes):
    clock = now()
    updated = db.analysisRuns.update_one(
        {"runId": run["runId"], "workerId": run["workerId"], "claimId": run["claimId"],
         "state": "running", "leaseUntil": {"$gt": clock}, "expiresAt": {"$gt": clock}},
        {"$set": changes},
    )
    return bool(updated.matched_count)


def invoke(run, module, settings):
    snapshot = Snapshot.model_validate(run["snapshot"])
    context = AnalysisContext(
        runId=run["runId"], projectId=run["caseId"], module=module,
        datasetIds=[item.datasetId for item in snapshot.datasets], inputs=run["inputs"],
        parameters={**snapshot.parameters.model_dump(mode="json"),
                    "case": snapshot.case.model_dump(mode="json"),
                    "datasets": [item.model_dump(mode="json") for item in snapshot.datasets]},
    )
    message = {"context": context.model_dump(mode="json"), "storage": str(settings.storage_dir),
               "data": str(settings.data_dir), "attempt": run["claimId"]}
    started = perf_counter()
    try:
        child = subprocess.run(
            [sys.executable, "-m", "worker.execute"], cwd=ROOT,
            input=json.dumps(message, allow_nan=False).encode(), stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=settings.worker_timeout_seconds, check=True,
        )
        result = AnalysisResult.model_validate_json(child.stdout)
        if (result.runId, result.module) != (context.runId, module):
            raise ValueError("Unexpected module response")
    except subprocess.TimeoutExpired:
        result = AnalysisResult(runId=context.runId, module=module, state="failed",
                                errors=[f"Module timed out after {settings.worker_timeout_seconds} seconds."])
    except (ValueError, subprocess.SubprocessError, OSError):
        result = AnalysisResult(runId=context.runId, module=module, state="failed",
                                errors=["Engine failed or returned an invalid response."])
    result.elapsedMs = round((perf_counter() - started) * 1000)
    return result


def process_one(db, settings, worker_id):
    run = claim(db, settings, worker_id)
    if run is None:
        return False
    log.info("Claimed run %s attempt %d", run["runId"], run["attempts"])
    results = run["results"]
    for module in MODULES:
        if module in results:
            continue
        deadline = now() + timedelta(seconds=settings.worker_timeout_seconds + 10)
        if not commit(db, run, {"leaseUntil": deadline}):
            return True
        result = invoke(run, module, settings).model_dump(mode="json")
        if not commit(db, run, {f"results.{module}": result}):
            return True
        results[module] = result
    states = {item["state"] for item in results.values()}
    state = "failed" if "failed" in states else "blocked" if "blocked" in states else "complete"
    if commit(db, run, {"state": state, "leaseUntil": None}):
        log.info("Finished run %s (%s)", run["runId"], state)
    return True
