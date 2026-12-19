"""Project-scoped reports derived from committed jobs and verified scientific artifacts."""

import json
from html import escape

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AnalysisRun, Dataset, Job, Project, Result, Status
from .qc import now, stored_qc
from .sequence_tools import digest

DEMO = "DEMO / SYNTHETIC DATA"
LIMITS = {
    "pairwise_mafft": "Selected forward regions only. Differences do not establish harm or orthology.",
    "plink_qc": "Diploid biallelic panel. Check assembly, missing calls and sample bias.",
    "offspring": "Seeded inheritance draws do not measure fitness.",
    "rescue": "Independent loci, paired simulations. No survival prediction.",
    "habitat": "Presence sampling can be biased. Controlled warming is not a climate forecast.",
}


def metrics(task, data):
    results = data.get("results", {})
    if task == "pairwise_mafft":
        return data["statistics"]
    if task == "plink_qc":
        return {
            "samples": len(results["samples"]),
            "variants": results["variants"],
            "polymorphic": results["polymorphic"],
        }
    if task == "offspring":
        return results["offspring"]
    if task == "rescue":
        return {
            k + " final heterozygosity": v[-1]["observed"]
            for k, v in results["series"].items()
        }
    if task == "habitat":
        values = {
            k + " km²": round(v["suitable_km2"], 2)
            for k, v in data["scenarios"].items()
        }
        values.update(
            {
                "records": len(data["points"]),
                "occupied cells": data["occupied_cells"],
                "training cells": data["training_cells"],
                "missing cells": data["missing_cells"],
                "threshold": data["parameters"]["threshold"],
            }
        )
        validation = data["validation"]
        if validation.get("held_out"):
            values["holdout capture"] = (
                f"{validation['captured']}/{validation['held_out']}"
            )
        return values
    return {}


def read_run(run, job, db, storage):
    row = {
        "task": job.task,
        "status": job.status.value,
        "error": job.error,
        "id": run.id if run else None,
        "job": job.id,
        "tool": run.tool if run else None,
        "version": run.tool_version if run else None,
        "date": job.created_at.isoformat() + "Z",
        "metrics": {},
        "warnings": [],
        "url": None,
        "limit": LIMITS.get(job.task),
        "synthetic": False,
    }
    if not run or job.status != Status.completed:
        return row
    outputs = db.scalars(select(Result).where(Result.run_id == run.id)).all()
    try:
        report = next(
            f for f in outputs if f.kind == "report" or f.filename == "report.json"
        )
        for f in outputs:
            if digest(storage.location(f.path)) != f.sha256:
                raise ValueError
        data = json.loads(storage.location(report.path).read_bytes())
        if data["id"] != run.id:
            raise ValueError
        if job.task == "habitat":
            url = f"/api/ecology/files/{run.id}/report.json"
            inputs = list(data["provenance"]["inputs"])
        elif job.task == "pairwise_mafft":
            url = f"/api/comparisons/{run.id}/download/report"
            inputs = [x["dataset_id"] for x in run.provenance["inputs"]]
        else:
            url = f"/api/population/runs/{run.id}/download/report"
            inputs = [job.dataset_id]
        sources = [db.get(Dataset, k) for k in inputs]
        if any(not d or d.project_id != job.project_id for d in sources):
            raise ValueError
        warnings = list(
            data.get("warnings", data.get("results", {}).get("warnings", []))
        )
        if data.get("maxent", {}).get("reason"):
            warnings.append(data["maxent"]["reason"])
        row.update(
            metrics=metrics(job.task, data),
            warnings=warnings,
            inputs=inputs,
            synthetic=any(d.attributes.get("origin") == "synthetic" for d in sources),
            url=url,
            sha256=report.sha256,
            parameters=run.parameters,
        )
    except (OSError, ValueError, KeyError, StopIteration, TypeError):
        row.update(
            status="unavailable",
            error="Missing or inconsistent run artifacts or input links.",
        )
    return row


def summary(db, storage, project_id):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Unknown project.")
    datasets = []
    for d in db.scalars(
        select(Dataset)
        .where(Dataset.project_id == project_id)
        .order_by(Dataset.created_at)
    ):
        a = d.attributes
        origin = a.get("origin") or (
            "public source" if a.get("provider") else "unverified"
        )
        datasets.append(
            {
                "id": d.id,
                "filename": d.filename,
                "format": d.format,
                "bytes": d.size_bytes,
                "source": d.source,
                "sha256": d.sha256,
                "origin": origin,
                "qc": stored_qc(a).get("status") or "unknown",
                "archived": bool(a.get("archived_at")),
                "accession": a.get("accession"),
                "license": a.get("licence"),
                "retrieved": a.get("retrieved_at"),
            }
        )
    jobs = db.execute(
        select(Job, AnalysisRun)
        .outerjoin(AnalysisRun, AnalysisRun.job_id == Job.id)
        .where(Job.project_id == project_id, Job.task != "dataset_qc")
        .order_by(Job.created_at.desc())
    )
    runs = [read_run(r, j, db, storage) for j, r in jobs]
    valid = [
        d for d in datasets if not d["archived"] and d["qc"] in ("valid", "warning")
    ]
    types = [d["format"] for d in valid]
    checks = [
        ("datasets", "Datasets & QC", None, bool(valid), "Upload and validate files"),
        (
            "genomics",
            "Comparative genomics",
            "pairwise_mafft",
            types.count("fasta") >= 2,
            "Select two FASTAs or paste records",
        ),
        ("crispr", "CRISPR provenance", None, False, "BLOCKED · provenance only"),
        (
            "population",
            "Population genetics",
            "plink_qc",
            bool(set(types) & {"vcf", "vcf.gz", "bcf"}),
            "Supply individual genotype calls",
        ),
        (
            "breeding",
            "Mendelian offspring",
            "offspring",
            any(r["task"] == "plink_qc" and r["status"] == "completed" for r in runs),
            "Run PLINK QC first",
        ),
        (
            "breeding",
            "12-founder rescue",
            "rescue",
            any(r["task"] == "plink_qc" and r["status"] == "completed" for r in runs),
            "Run PLINK QC first",
        ),
        (
            "ecology",
            "Ecology & climate",
            "habitat",
            "geotiff" in types,
            "Import environmental grids",
        ),
    ]
    stages = []
    for slug, title, task, ready, hint in checks:
        matches = [r for r in runs if r["task"] == task]
        count = sum(r["status"] == "completed" for r in matches)
        state = (
            matches[0]["status"] if matches else ("Review inputs" if ready else hint)
        )
        if slug == "datasets":
            state = f"{len(valid)} active files passed QC or have warnings"
        stages.append({"slug": slug, "title": title, "state": state, "count": count})
    return {
        "id": project.id,
        "name": project.name,
        "species": project.species,
        "date": now(),
        "synthetic": any(d["origin"] == "synthetic" for d in datasets),
        "datasets": datasets,
        "runs": runs,
        "stages": stages,
    }


def clean(value):
    return (
        escape(" ".join(str(value).split())).replace("[", "&#91;").replace("!", "&#33;")
    )


def markdown(s):
    lines = ["# " + clean(s["name"]), s["date"], clean(s["species"])]
    if s["synthetic"]:
        lines.append("**" + DEMO + "** · Synthetic inputs are marked individually.")
    lines += ["## Workflow"] + [
        clean(x["title"]) + " — " + clean(x["state"]) for x in s["stages"]
    ]
    lines += ["## Inputs"]
    for d in s["datasets"]:
        lines.append("### " + clean(d["filename"]))
        if d["origin"] == "synthetic":
            lines.append("**" + DEMO + "**")
        lines.append(
            clean(
                f"{d['format']} · {d['bytes']} bytes · {d['origin']} · QC {d['qc']} · {'archived' if d['archived'] else 'active'}"
            )
        )
        lines.append(clean(d["source"]))
        lines.append(
            clean(
                " · ".join(
                    str(v) for v in (d["accession"], d["license"], d["retrieved"]) if v
                )
            )
        )
        lines.append(f"Dataset `{d['id']}` · SHA-256 `{d['sha256']}`")
    lines += ["## Analysis history"]
    for r in s["runs"]:
        lines.append("### " + r["task"] + " · " + r["status"])
        if r["synthetic"]:
            lines.append("**" + DEMO + "**")
        lines.append(
            clean(f"{r['tool']} {r['version']} · {r['date']} · job {r['job']}")
        )
        if r["error"]:
            lines.append(clean(r["error"]))
        if r["url"]:
            lines.append(
                " · ".join(
                    clean(f"{k.replace('_', ' ')} = {v}")
                    for k, v in r["metrics"].items()
                )
            )
            lines.append("Input IDs · " + ", ".join(r["inputs"]))
            lines.append("Run " + r["id"] + " · report SHA-256 `" + r["sha256"] + "`")
            lines.extend(clean(w) for w in r["warnings"])
            lines.append(
                "Parameters\n\n    "
                + json.dumps(r["parameters"], ensure_ascii=False, indent=2).replace(
                    "\n", "\n    "
                )
            )
        lines.append(clean(r["limit"]))
    return "\n\n".join(lines) + "\n"


def report_router(session, storage):
    router = APIRouter(prefix="/api/projects", tags=["Reports"])
    db_dep = Depends(session)

    @router.get("/{project_id}/report")
    def report(project_id: str, download: bool = False, db: Session = db_dep):
        result = summary(db, storage, project_id)
        if download:
            return Response(
                markdown(result),
                media_type="text/markdown",
                headers={
                    "Content-Disposition": f'attachment; filename="project-{project_id}.md"'
                },
            )
        return result

    return router
