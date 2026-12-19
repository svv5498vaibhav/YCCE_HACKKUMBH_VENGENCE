"""Two selected, forward-oriented records per synchronous MAFFT comparison."""

import io
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import Bio
from Bio import SeqIO
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import qc
from . import sequence_tools as tools
from .alignment import compare, parse_alignment
from .datasets import timestamp
from .models import AnalysisRun, Dataset, Job, Project, Result, Status
from .storage import DiskStorage

MAX_LENGTH = 10000
TASK = "pairwise_mafft"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: Literal["unverified", "synthetic"] = "unverified"
    dataset_id: str | None = Field(None, max_length=36)
    fasta: str | None = Field(None, max_length=50000)
    molecule: Literal["DNA", "RNA", "protein"] = "DNA"
    start: int | None = Field(None, ge=1)
    end: int | None = Field(None, ge=1)


class Comparison(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: str
    reference: Input
    query: Input
    annotate: bool = False


def require(ok, message):
    if not ok:
        raise HTTPException(422, message)


def read_input(spec, label, project_id, db, storage):
    require(
        bool(spec.dataset_id) != bool(spec.fasta),
        f"Supply one dataset or pasted sequence for {label}.",
    )
    raw = None
    if spec.dataset_id:
        dataset = db.get(Dataset, spec.dataset_id)
        require(
            dataset
            and dataset.project_id == project_id
            and dataset.format == "fasta"
            and not dataset.attributes.get("archived_at"),
            f"{label} must be an active FASTA in this project.",
        )
        report = qc.stored_qc(dataset.attributes)
        require(
            report.get("status") in {"valid", "warning"}
            and report["summary"].get("records") == 1
            and report["summary"].get("molecule") in ("DNA", "RNA", "protein"),
            "Validate a single-record FASTA first.",
        )
        path = storage.location(dataset.path)
        require(
            path.is_file() and tools.digest(path) == dataset.sha256,
            "File missing or checksum changed. Revalidate the dataset.",
        )
        with path.open(encoding="utf-8-sig") as f:
            record = SeqIO.read(f, "fasta")
    else:
        text = spec.fasta.strip()
        require(text and text.isascii(), "Paste a nonempty ASCII sequence.")
        if not text.startswith(">"):
            text = f">{label}\n{text}"
        raw = (text + "\n").encode()
        report = qc.validate(io.StringIO(text), "fasta", spec.molecule)
        require(not report["errors"], "; ".join(report["errors"]))
        require(report["summary"]["records"] == 1, "Paste one FASTA record per input.")
        record = SeqIO.read(io.StringIO(text), "fasta")
        dataset = Dataset(
            project_id=project_id,
            filename=f"{label}.fasta",
            format="fasta",
            source="Pasted for comparison",
            attributes={
                "molecule": spec.molecule,
                "qc": report,
                "origin": spec.origin,
                "label": "DEMO / SYNTHETIC DATA"
                if spec.origin == "synthetic"
                else None,
            },
        )
    molecule = report["summary"]["molecule"]
    start, end = spec.start or 1, spec.end or len(record.seq)
    require(
        1 <= start <= end <= len(record.seq),
        f"{label} region must fall within 1–{len(record.seq)}.",
    )
    require(
        end - start + 1 <= MAX_LENGTH,
        f"Choose a {label} region of at most {MAX_LENGTH:,} residues.",
    )
    sequence = str(record.seq[start - 1 : end]).upper()
    require("*" not in sequence, "Select a region without protein stop symbols.")
    return (
        dataset,
        raw,
        sequence,
        {
            "record_id": record.id,
            "start": start,
            "end": end,
            "molecule": molecule,
            "filename": dataset.filename,
            "source": dataset.source,
            "origin": dataset.attributes.get("origin", "unverified"),
            "warnings": report.get("warnings") or [],
        },
    )


def snapshot(run, job):
    return {
        "id": run.id,
        "project_id": job.project_id,
        "created_at": run.created_at.isoformat() + "Z",
        "status": job.status.value,
        "error": job.error,
        "tool": run.tool,
        "version": run.tool_version,
        "parameters": run.parameters,
        "provenance": run.provenance,
    }


def comparison_router(session, storage: DiskStorage):
    router = APIRouter(prefix="/api/comparisons", tags=["Comparative genomics"])
    db_dep = Depends(session)

    @router.get("/tools")
    def available():
        return tools.capabilities()

    def query():
        return (
            select(AnalysisRun, Job)
            .join(Job, Job.id == AnalysisRun.job_id)
            .where(Job.task == TASK)
        )

    def resolve(run_id, db):
        pair = db.execute(query().where(AnalysisRun.id == run_id)).first()
        if not pair:
            raise HTTPException(404, "Comparison not found.")
        return pair

    def artifact(run_id, kind, db):
        result = db.scalar(
            select(Result).where(Result.run_id == run_id, Result.kind == kind)
        )
        if not result:
            raise HTTPException(404, "Result not available.")
        path = storage.location(result.path)
        if not path.is_file() or tools.digest(path) != result.sha256:
            raise HTTPException(409, "Result missing or checksum mismatch.")
        return result, path

    @router.get("")
    def history(project_id: str, db: Session = db_dep):
        return [
            snapshot(run, job)
            for run, job in db.execute(
                query()
                .where(Job.project_id == project_id)
                .order_by(AnalysisRun.created_at.desc())
            )
        ]

    @router.get("/{run_id}")
    def detail(run_id: str, db: Session = db_dep):
        run, job = resolve(run_id, db)
        if job.status != Status.completed:
            return snapshot(run, job)
        result, path = artifact(run_id, "report", db)
        return {
            **json.loads(path.read_text(encoding="utf-8")),
            "report_sha256": result.sha256,
        }

    @router.get("/{run_id}/download/{kind}")
    def download(
        run_id: str, kind: Literal["alignment", "report"], db: Session = db_dep
    ):
        resolve(run_id, db)
        result, path = artifact(run_id, kind, db)
        return FileResponse(
            path, filename=result.filename, media_type="application/octet-stream"
        )

    @router.post("", status_code=201)
    def launch(request: Comparison, db: Session = db_dep):
        if not db.get(Project, request.project_id):
            raise HTTPException(404, "Project not found.")
        inputs = [
            read_input(spec, label, request.project_id, db, storage)
            for spec, label in [
                (request.reference, "reference"),
                (request.query, "query"),
            ]
        ]
        molecule = inputs[0][3]["molecule"]
        require(
            inputs[1][3]["molecule"] == molecule,
            "Choose matching molecule types. DNA, RNA and protein are compared separately.",
        )
        protein = molecule == "protein"
        binary = tools.executable("mafft")
        version = tools.version([binary, "--version"])
        if not version:
            raise HTTPException(503, "MAFFT blocked. " + tools.INSTALL)
        seqs = [item[2] for item in inputs]
        args = [
            "--thread",
            "1",
            "--inputorder",
            "--amino" if protein else "--nuc",
            "pair.fa",
        ]
        job = Job(
            project_id=request.project_id,
            task=TASK,
            status=Status.running,
            started_at=timestamp(),
        )
        created = []
        try:
            for dataset, raw, _, info in inputs:
                if raw:
                    saved = storage.save(io.BytesIO(raw))
                    created.append(saved["path"])
                    for k, v in saved.items():
                        setattr(dataset, k, v)
                    db.add(dataset)
                    db.flush()
                info.update(dataset_id=dataset.id, sha256=dataset.sha256)
            db.add(job)
            db.flush()
            run = AnalysisRun(
                job_id=job.id,
                tool="MAFFT",
                tool_version=version,
                parameters={
                    "arguments": args,
                    "timeout_seconds": tools.TIMEOUT,
                    "orientation": "forward",
                    "annotate": request.annotate,
                },
                provenance={
                    "inputs": [item[3] for item in inputs],
                    "biopython": Bio.__version__,
                    "method_version": 1,
                },
            )
            db.add(run)
            db.commit()
        except Exception:
            db.rollback()
            for key in created:
                storage.delete(key)
            raise
        outputs = []
        diagnostics = {}
        try:
            with TemporaryDirectory(prefix="geneark-") as temp:
                directory = Path(temp)
                normalized = [
                    s.replace("U", "T") if molecule == "RNA" else s for s in seqs
                ]
                (directory / "pair.fa").write_bytes(
                    f">reference\n{normalized[0]}\n>query\n{normalized[1]}\n".encode(
                        "ascii"
                    )
                )
                proc = tools.invoke([binary, *args], directory)
                diagnostics = {
                    "exit_code": proc.returncode,
                    "stderr": proc.stderr[-4000:].replace(temp, "[workdir]"),
                }
                if proc.returncode:
                    raise ValueError(f"MAFFT exited with code {proc.returncode}.")
                rows = parse_alignment(proc.stdout, normalized)
                if molecule == "RNA":
                    rows = [s.replace("T", "U") for s in rows]
                stats, events = compare(rows, protein)
                for event in events:
                    if event["reference_record_position"] is not None:
                        event["reference_record_position"] += inputs[0][3]["start"] - 1
                warnings = list(
                    dict.fromkeys(w for item in inputs for w in item[3]["warnings"])
                )
                if seqs[0] == seqs[1]:
                    warnings.append(
                        "Identical inputs. This is an alignment control and provides no independent homology evidence."
                    )
                if molecule == "RNA":
                    warnings.append("RNA U was aligned as T and restored to U.")
                if stats["ambiguous_columns"]:
                    warnings.append(
                        "Ambiguous columns are excluded from the match count."
                    )
                if any(e["evidence"] == "uncertain" for e in events):
                    warnings.append(
                        "Terminal gaps or ambiguous symbols require review."
                    )
                evidence = (
                    tools.blast(directory, normalized, protein)
                    if seqs[0] != seqs[1]
                    else {
                        "status": "skipped for identical inputs",
                        "tool": "blastp" if protein else "blastn",
                    }
                )
                if evidence["status"] == "failed":
                    warnings.append(
                        "BLAST search failed. No similarity evidence available."
                    )
                annotation = {"status": "not requested"}
                if request.annotate:
                    annotation = (
                        tools.annotate(
                            directory,
                            seqs[0],
                            inputs[0][0].attributes.get("assembly"),
                            events,
                            inputs[0][3]["start"],
                        )
                        if molecule == "DNA"
                        else {"status": "blocked", "reason": "Annotation requires DNA."}
                    )
                    if annotation["status"] == "blocked":
                        warnings.append(annotation["reason"])
                for event in events:
                    event["review"] = (
                        "uncertain"
                        if event["evidence"] == "uncertain"
                        else (
                            "prediction available"
                            if event["consequences"]
                            else "unannotated"
                        )
                    )

            def save(kind, filename, raw):
                meta = storage.save(io.BytesIO(raw))
                outputs.append(meta["path"])
                db.add(Result(run_id=run.id, kind=kind, filename=filename, **meta))
                return meta["sha256"]

            alignment = f">reference\n{rows[0]}\n>query\n{rows[1]}\n".encode("ascii")
            checksum = save("alignment", "alignment.fasta", alignment)
            job.status = Status.completed
            job.finished_at = timestamp()
            run.provenance = {**run.provenance, **diagnostics}
            report = {
                **snapshot(run, job),
                "label": "DEMO / SYNTHETIC DATA"
                if any(i[3]["origin"] == "synthetic" for i in inputs)
                else None,
                "statistics": stats,
                "differences": events,
                "blast": evidence,
                "annotation": annotation,
                "warnings": warnings,
                "alignment_sha256": checksum,
                "rows": rows,
                "coordinates": "One-based inclusive alignment columns. Record positions count ungapped input residues. Only separately verified contig positions are genomic.",
                "scoring": "Percent of all alignment columns. Identity counts exact canonical matches. Similarity counts positive BLOSUM62 scores for proteins and exact canonical nucleotide matches otherwise.",
                "interpretation": "Differences are observations relative to the first input. Predictions are for review only. No harmfulness or orthology inferred.",
            }
            save("report", "comparison.json", json.dumps(report, indent=2).encode())
            db.commit()
            return report
        except Exception as exc:  # noqa: BLE001 - persist failure even if a tool parser raises unexpectedly
            db.rollback()
            for key in outputs:
                storage.delete(key)
            job.status = Status.failed
            job.finished_at = timestamp()
            if isinstance(exc, subprocess.TimeoutExpired):
                job.error = "MAFFT exceeded its timeout."
                diagnostics = {
                    "exit_code": None,
                    "stderr": (exc.stderr or b"").decode(errors="replace")[-4000:],
                }
            elif isinstance(exc, ValueError):
                job.error = str(exc)[:350]
            else:
                job.error = (
                    "Comparison failed. Check local tool configuration and storage."
                )
            run.provenance = {**run.provenance, **diagnostics}
            db.commit()
            return snapshot(run, job)

    return router
