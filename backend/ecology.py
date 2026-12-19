"""Ecology jobs run inline, following the local population service."""

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import habitat, qc
from .datasets import timestamp
from .models import AnalysisRun, Dataset, Job, Project, Result, Status
from .sequence_tools import digest


def ecology_router(session, storage):
    router = APIRouter(prefix="/api/ecology", tags=["Ecology"])
    dep = Depends(session)

    @router.get("/tools")
    def tools():
        return habitat.detect()[0]

    @router.get("/{project_id}/runs")
    def history(project_id: str, db: Session = dep):
        return [
            {
                "id": r.id,
                "engine": r.tool,
                "species": r.parameters["species"],
                "created_at": r.created_at.isoformat() + "Z",
            }
            for r in db.scalars(
                select(AnalysisRun)
                .join(Job)
                .where(
                    Job.project_id == project_id,
                    Job.task == "habitat",
                    Job.status == Status.completed,
                )
                .order_by(AnalysisRun.created_at.desc())
            )
        ]

    @router.get("/files/{run_id}/{name}")
    def download(run_id: str, name: str, db: Session = dep):
        result = db.scalar(
            select(Result).where(
                Result.run_id == run_id,
                Result.kind == "habitat",
                Result.filename == name,
            )
        )
        if not result:
            raise HTTPException(404, "Output unavailable.")
        path = storage.location(result.path)
        if not path.is_file() or digest(path) != result.sha256:
            raise HTTPException(409, "Habitat file missing or changed.")
        return FileResponse(
            path,
            filename=name,
            content_disposition_type="inline"
            if name.endswith(".png")
            else "attachment",
        )

    @router.post("/{project_id}/runs", status_code=201)
    def create(project_id: str, spec: habitat.Study, db: Session = dep):
        if not db.get(Project, project_id):
            raise HTTPException(404, "Project unavailable.")
        paths = {}
        inputs = {}

        def load(id, fmt):
            row = db.get(Dataset, id)
            if (
                not row
                or row.project_id != project_id
                or row.format != fmt
                or row.attributes.get("archived_at")
                or qc.stored_qc(row.attributes).get("status")
                not in ("valid", "warning")
            ):
                raise HTTPException(
                    422, "Use active validated datasets from this project."
                )
            path = storage.location(row.path)
            if not path.is_file() or digest(path) != row.sha256:
                raise HTTPException(409, "Dataset missing or checksum mismatch.")
            paths[id] = path
            inputs[id] = {
                "filename": row.filename,
                "sha256": row.sha256,
                "source": row.source,
                "metadata": row.attributes,
            }
            return row

        for l in spec.layers:
            load(l.dataset_id, "geotiff")
            if l.future_id:
                load(l.future_id, "geotiff")
        points = []
        if spec.occurrences:
            row = load(spec.occurrences, "json")
            if (
                row.attributes.get("kind") != "presence_snapshot"
                or row.attributes["species"].casefold() != spec.species.casefold()
            ):
                raise HTTPException(422, "Choose a GBIF snapshot for this species.")
            points = json.loads(paths[row.id].read_bytes())["points"]
        job = Job(
            project_id=project_id,
            dataset_id=spec.layers[0].dataset_id,
            task="habitat",
            status=Status.running,
            started_at=timestamp(),
        )
        db.add(job)
        db.commit()
        files = {}
        try:
            with TemporaryDirectory(prefix="habitat-") as tmp:
                work = Path(tmp)
                data = habitat.calculate(spec, paths, points, work)
                run = AnalysisRun(
                    job_id=job.id,
                    tool=data["engine"],
                    tool_version=(
                        data["maxent"]["version"] if data["engine"] == "MaxEnt" else "1"
                    ),
                    parameters=spec.model_dump(),
                    provenance={
                        "inputs": inputs,
                        "software": data["maxent"],
                        "rasterio": habitat.rasterio.__version__,
                        "numpy": habitat.np.__version__,
                    },
                )
                db.add(run)
                db.flush()

                def save(name, stream):
                    meta = storage.save(stream)
                    files[name] = meta
                    db.add(
                        Result(
                            run_id=run.id,
                            kind="habitat",
                            filename=name,
                            attributes={},
                            **meta,
                        )
                    )

                for file in work.iterdir():
                    if file.suffix in (".tif", ".png", ".zip") and file.is_file():
                        with file.open("rb") as f:
                            save(file.name, f)
                report = dict(
                    **data,
                    label="DEMO / SYNTHETIC DATA"
                    if any(
                        v["metadata"].get("origin") == "synthetic"
                        for v in inputs.values()
                    )
                    else None,
                    version=run.tool_version,
                    id=run.id,
                    job=job.id,
                    created_at=qc.now(),
                    parameters=run.parameters,
                    provenance=run.provenance,
                    points=points,
                    files={k: v["sha256"] for k, v in files.items()},
                )
                save(
                    "report.json",
                    io.BytesIO(json.dumps(report, allow_nan=False).encode()),
                )
                job.status = Status.completed
                job.finished_at = timestamp()
                db.commit()
                return report
        except Exception as exc:
            db.rollback()
            for f in files.values():
                storage.delete(f["path"])
            job.status = Status.failed
            job.finished_at = timestamp()
            job.error = (
                str(exc)
                if isinstance(exc, ValueError)
                else "Processing failed. Check the GeoTIFFs and storage."
            )
            db.commit()
            raise HTTPException(422, job.error) from exc

    return router
