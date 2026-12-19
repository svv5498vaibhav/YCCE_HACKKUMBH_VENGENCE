"""Read-only dataset provenance. No sequence content or analysis results are exported."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AnalysisRun, Dataset, Job, Project, Status
from .qc import stored_qc
from .sequence_tools import digest
from .storage import DiskStorage


def evidence_router(session, storage: DiskStorage):
    router = APIRouter(prefix="/api/crispr", tags=["Dataset provenance"])
    db_dep = Depends(session)

    @router.get("/datasets/{dataset_id}/report")
    def report(
        dataset_id: str,
        response: Response,
        download: bool = False,
        db: Session = db_dep,
    ):
        dataset = db.get(Dataset, dataset_id)
        if dataset is None or dataset.attributes.get("archived_at"):
            raise HTTPException(404, "Active dataset not found.")
        if dataset.format != "fasta":
            raise HTTPException(422, "This report covers FASTA datasets only.")

        project = db.get(Project, dataset.project_id)
        metadata = dataset.attributes
        qc = stored_qc(metadata)
        try:
            checksum = digest(storage.location(dataset.path))
            integrity = "verified" if checksum == dataset.sha256 else "mismatch"
        except (OSError, ValueError):
            integrity = "unavailable"

        history = []
        runs = (
            select(AnalysisRun)
            .join(Job)
            .where(
                Job.project_id == project.id,
                Job.task == "pairwise_mafft",
                Job.status == Status.completed,
            )
            .order_by(AnalysisRun.created_at.desc())
        )
        for run in db.scalars(runs):
            if any(
                item.get("dataset_id") == dataset.id
                and item.get("sha256") == dataset.sha256
                for item in run.provenance.get("inputs", [])
            ):
                history.append(
                    {
                        "id": run.id,
                        "tool": run.tool,
                        "version": run.tool_version,
                        "created_at": run.created_at.replace(tzinfo=UTC),
                    }
                )

        response.headers["Cache-Control"] = "no-store"
        if download:
            response.headers["Content-Disposition"] = (
                f'attachment; filename="provenance-{dataset.id}.json"'
            )
        return {
            "scope": "Dataset provenance only. No editing analysis or safety assessment was performed.",
            "generated_at": datetime.now(UTC),
            "label": "DEMO / SYNTHETIC DATA"
            if metadata.get("origin") == "synthetic"
            else None,
            "project": {"id": project.id, "name": project.name},
            "dataset": {
                "id": dataset.id,
                "filename": dataset.filename,
                "sha256": dataset.sha256,
                "integrity": integrity,
                "source": dataset.source,
                "size_bytes": dataset.size_bytes,
                "created_at": dataset.created_at.replace(tzinfo=UTC),
                **{
                    k: metadata.get(k) or None
                    for k in (
                        "species",
                        "assembly",
                        "licence",
                        "accession",
                        "doi",
                        "retrieved_at",
                    )
                },
            },
            "qc": {
                "status": qc.get("status", "unchecked"),
                "summary": {
                    key: qc.get("summary", {}).get(key)
                    for key in ("records", "molecule", "total_length", "ambiguous", "duplicates")
                },
                "job_id": qc.get("job_id"),
                "checked_at": qc.get("checked_at"),
                "reference_completeness": "unverified",
            },
            "comparisons": history,
            "evidence": [
                {
                    "label": "Guide discovery",
                    "status": "unavailable",
                    "reason": "Guide discovery is not implemented.",
                },
                {
                    "label": "On-target prediction",
                    "status": "unavailable",
                    "reason": "Azimuth / Rule Set 2 was not run. No score is available.",
                },
                {
                    "label": "Off-target evidence",
                    "status": "unavailable",
                    "reason": "Cas-OFFinder was not run. No hit count is available.",
                },
            ],
        }

    return router
