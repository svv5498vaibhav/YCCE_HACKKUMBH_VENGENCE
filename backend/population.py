"""Persistent PLINK QC and scoped, single-dataset Mendelian demos."""

import io
import json
import shutil
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import genotypes as gt
from . import inheritance as model
from .datasets import timestamp
from .models import AnalysisRun, Dataset, Job, Project, Result, Status
from .sequence_tools import digest
from .qc import stored_qc
from .storage import DiskStorage

TASKS = ("plink_qc", "offspring", "rescue")


def population_router(session, storage: DiskStorage):
    router = APIRouter(prefix="/api/population", tags=["Population genetics"])
    db_dep = Depends(session)

    @router.get("/tools")
    def tools():
        return {
            "plink": gt.version(),
            "slim_detected": bool(shutil.which("slim")),
            "engine": model.ENGINE,
            "version": model.VERSION,
        }

    def source(db, dataset_id):
        row = db.get(Dataset, dataset_id)
        if not row or row.attributes.get("archived_at"):
            raise HTTPException(404, "Active genotype dataset not found.")
        qc = stored_qc(row.attributes)
        if (
            row.format not in gt.FORMATS
            or qc.get("status") not in {"valid", "warning"}
            or not qc["summary"].get("complete_calls")
        ):
            raise HTTPException(
                422,
                "Use a validated VCF or BCF containing individual genotype calls. FASTA and sites-only files cannot be used.",
            )
        path = storage.location(row.path)
        if not path.is_file() or digest(path) != row.sha256:
            raise HTTPException(
                409, "Input missing or checksum changed. Revalidate the file."
            )
        return row, path

    def summary(run, job):
        return {
            "id": run.id,
            "created_at": run.created_at.isoformat() + "Z",
            "status": job.status.value,
            "job_id": job.id,
            "task": job.task,
            "tool": run.tool,
            "version": run.tool_version,
            "error": job.error,
            "input": run.provenance,
            "parameters": run.parameters,
        }

    def lookup(db, run_id):
        run = db.get(AnalysisRun, run_id)
        job = db.get(Job, run.job_id) if run else None
        if not job or job.task not in TASKS:
            raise HTTPException(404, "Population run not found.")
        return run, job

    def artifact(db, run_id, kind):
        file = db.scalar(
            select(Result).where(Result.run_id == run_id, Result.kind == kind)
        )
        if not file:
            raise HTTPException(404, "Output unavailable.")
        path = storage.location(file.path)
        if not path.is_file() or digest(path) != file.sha256:
            raise HTTPException(409, "Stored analysis output missing or changed.")
        return file, path

    @router.get("/datasets/{dataset_id}/runs")
    def history(dataset_id: str, db: Session = db_dep):
        rows = db.execute(
            select(AnalysisRun, Job)
            .join(Job)
            .where(Job.dataset_id == dataset_id, Job.task.in_(TASKS))
            .order_by(AnalysisRun.created_at.desc())
        )
        return [summary(r, j) for r, j in rows]

    @router.get("/runs/{run_id}")
    def detail(run_id: str, db: Session = db_dep):
        run, job = lookup(db, run_id)
        if job.status != Status.completed:
            return summary(run, job)
        _, path = artifact(db, run_id, "report")
        return json.loads(path.read_text(encoding="utf-8"))

    @router.get("/runs/{run_id}/download/{kind}")
    def download(run_id: str, kind: Literal["report", "plink"], db: Session = db_dep):
        lookup(db, run_id)
        file, path = artifact(db, run_id, kind)
        return FileResponse(
            path,
            filename=file.filename,
            media_type="application/json" if kind == "report" else "application/zip",
        )

    def execute(db, row, task, version, parameters, worker):
        project = db.get(Project, row.project_id)
        origin = row.attributes.get("origin", "unverified")
        label = (
            gt.SYNTHETIC
            if origin == "synthetic"
            else (
                "Observed genotypes (declared by uploader)"
                if origin == "observed"
                else "Genotype origin unverified"
            )
        )
        provenance = {
            "project_id": row.project_id,
            "project": project.name,
            "species": row.attributes.get("species")
            or (project.species if origin != "synthetic" else None),
            "dataset_id": row.id,
            "filename": row.filename,
            "source": row.source,
            "sha256": row.sha256,
            "assembly": row.attributes.get("assembly"),
            "origin": origin,
            "label": label,
            "generator_seed": row.attributes.get("seed"),
            "generator": row.attributes.get("generator"),
            "accession": row.attributes.get("accession"),
            "licence": row.attributes.get("licence"),
            "numpy": np.__version__,
        }
        job = Job(
            project_id=row.project_id,
            dataset_id=row.id,
            task=task,
            status=Status.running,
            started_at=timestamp(),
        )
        db.add(job)
        db.flush()
        run = AnalysisRun(
            job_id=job.id,
            tool="PLINK 2" if task == "plink_qc" else model.ENGINE,
            tool_version=version,
            parameters=parameters,
            provenance=provenance,
        )
        db.add(run)
        db.commit()
        files = []
        prefix = (
            ("synthetic-" if origin == "synthetic" else "") + task + "-" + run.id[:8]
        )

        def save(kind, extension, stream):
            data = storage.save(stream)
            files.append(data["path"])
            db.add(
                Result(
                    run_id=run.id,
                    filename=prefix + extension,
                    kind=kind,
                    attributes={"label": label},
                    **data,
                )
            )
            return data["sha256"]

        commands = []
        try:
            with TemporaryDirectory(prefix="geneark-pop-") as work:
                directory = Path(work)
                results = worker(directory, commands, save)
                job.status = Status.completed
                job.finished_at = timestamp()
                run.parameters = {**parameters, "commands": commands}
                report = {
                    **summary(run, job),
                    "results": results,
                    "label": "DEMO / SYNTHETIC DATA" if origin == "synthetic" else None,
                }
                raw = json.dumps(report, ensure_ascii=False, allow_nan=False).encode()
                save("report", ".json", io.BytesIO(raw))
                if task == "plink_qc":
                    archive = directory / "outputs.zip"
                    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
                        bundle.writestr("report.json", raw)
                        bundle.writestr("ORIGIN.txt", label.encode())
                        for name in results["files"]:
                            bundle.write(directory / name, name)
                    with archive.open("rb") as stream:
                        save("plink", ".zip", stream)
                db.commit()
                return report
        except Exception as exc:
            db.rollback()
            for key in files:
                storage.delete(key)
            job.status = Status.failed
            job.finished_at = timestamp()
            job.error = (
                str(exc)
                if isinstance(exc, ValueError)
                else "Population analysis failed while processing files."
            )
            run.parameters = {**parameters, "commands": commands}
            db.commit()
            if isinstance(exc, ValueError):
                raise HTTPException(422, job.error) from exc
            raise

    @router.post("/datasets/{dataset_id}/qc", status_code=201)
    def qc(dataset_id: str, db: Session = db_dep):
        row, path = source(db, dataset_id)
        version = gt.version()
        if not version:
            raise HTTPException(
                503,
                "PLINK 2 unavailable. Install the official build and set PLINK2_BIN in .env.",
            )

        def worker(directory, commands, save):
            vcf = gt.to_vcf(path, row.format, directory, commands)
            panel = gt.parse(vcf, row.attributes.get("assembly"))
            result = gt.metrics(directory, row.format, panel, commands)
            matrix = directory / "panel.npz"
            np.savez_compressed(
                matrix, calls=panel.calls, loci=panel.loci, samples=panel.samples
            )
            with matrix.open("rb") as f:
                result["panel_sha256"] = save("panel", ".npz", f)
            result["output_sha256"] = {
                name: digest(directory / name) for name in result["files"]
            }
            return result

        return execute(
            db,
            row,
            "plink_qc",
            version,
            {"ploidy": 2, "missing": "retain as missing", "autosomes": "1–95"},
            worker,
        )

    def start_model(db, qc_id, task, body):
        run, job = lookup(db, qc_id)
        if job.task != "plink_qc" or job.status != Status.completed:
            raise HTTPException(409, "Choose completed PLINK QC.")
        row, _ = source(db, job.dataset_id)
        if row.sha256 != run.provenance["sha256"]:
            raise HTTPException(409, "Genotypes have changed since QC.")
        if row.attributes.get("origin") not in {"observed", "synthetic"}:
            raise HTTPException(
                422,
                "Declare observed or synthetic origin when uploading a genotype panel for breeding.",
            )
        file, path = artifact(db, qc_id, "panel")

        def worker(directory, commands, save):
            with np.load(path, allow_pickle=False) as data:
                panel = gt.Panel(
                    data["samples"].tolist(),
                    data["loci"].tolist(),
                    data["calls"],
                    "",
                    [],
                )
            result = (
                model.offspring(panel, body)
                if task == "offspring"
                else model.simulate(panel, body)
            )
            result["interpretation"] = (
                "Simulated outcomes only. No individual fitness or conservation benefit is inferred."
            )
            return result

        return execute(
            db,
            row,
            task,
            model.VERSION,
            {
                **body.model_dump(mode="json"),
                "qc_id": qc_id,
                "panel_sha256": file.sha256,
            },
            worker,
        )

    @router.post("/runs/{qc_id}/offspring", status_code=201)
    def breed(qc_id: str, request: model.Cross, db: Session = db_dep):
        return start_model(db, qc_id, "offspring", request)

    @router.post("/runs/{qc_id}/rescue", status_code=201)
    def rescue(qc_id: str, request: model.Scenario, db: Session = db_dep):
        return start_model(db, qc_id, "rescue", request)

    return router
