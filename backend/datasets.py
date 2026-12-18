import hashlib
import io
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal
from zipfile import BadZipFile, ZipFile

from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, field_serializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import genotypes, qc, sources, occurrences
from .models import Dataset, Job, Project, Status
from .storage import DiskStorage


class DatasetView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime
    project_id: str
    filename: str
    format: str
    source: str
    sha256: str
    size_bytes: int
    attributes: dict

    @field_serializer("created_at")
    def utc(self, value):
        return value.replace(tzinfo=UTC).isoformat()


def timestamp():
    return datetime.now(UTC).replace(tzinfo=None)


def format_of(name):
    try:
        return qc.identify(name)
    except ValueError as exc:
        raise HTTPException(415, str(exc))


def dataset_router(session, storage: DiskStorage):
    router = APIRouter(prefix="/api", tags=["Datasets"])

    db_dependency = Depends(session)

    def dataset(dataset_id: str, db: Session = db_dependency):
        row = db.get(Dataset, dataset_id)
        if row is None:
            raise HTTPException(404, "Dataset not found.")
        return row

    row_dependency = Depends(dataset)

    def project(project_id: str, db: Session = db_dependency):
        if not db.get(Project, project_id):
            raise HTTPException(404, "Project not found.")
        return project_id

    def location(row):
        path = storage.location(row.path)
        if not path.is_file():
            raise HTTPException(410, "Stored file unavailable.")
        return path

    def inspect(row, db, verify):
        fmt = format_of(row.filename)
        started = timestamp()
        path = location(row)
        changed = False
        if verify:
            with path.open("rb") as stream:
                changed = (
                    hashlib.file_digest(stream, "sha256").hexdigest() != row.sha256
                )
        if changed:
            report = {
                "status": "invalid",
                "checked_at": qc.now(),
                "summary": {},
                "warnings": [],
                "errors": ["Stored bytes differ from the original checksum."],
                "readiness": "Blocked",
            }
        else:
            report = qc.validate(path, fmt, row.attributes.get("molecule", "auto"))
        if fmt == "bcf" and not verify and report["status"] == "invalid":
            raise HTTPException(
                415,
                "BCF could not be decoded by PLINK 2. Check the BCF2 format and sample calls.",
            )
        if report["summary"].get("synthetic"):
            row.attributes = {
                **row.attributes,
                "origin": "synthetic",
                "label": genotypes.SYNTHETIC,
            }
        if row.attributes.get("metadata_warning"):
            report["warnings"].append(row.attributes["metadata_warning"])
            if report["status"] == "valid":
                report["status"] = "warning"
        db.add(row)
        db.flush()
        job = Job(
            project_id=row.project_id,
            dataset_id=row.id,
            task="dataset_qc",
            status=Status.completed,
            started_at=started,
            finished_at=timestamp(),
        )
        db.add(job)
        db.flush()
        row.format = fmt
        row.attributes = {**row.attributes, "qc": {**report, "job_id": job.id}}
        db.commit()
        return row

    def register(db, project_id, name, stream, source, attrs):
        fmt = format_of(name)
        info = storage.save(stream, geopackage=fmt == "gpkg")
        try:
            if not info["size_bytes"]:
                raise HTTPException(422, "File is empty.")
            if fmt == "shapefile":
                try:
                    with ZipFile(storage.location(info["path"])) as archive:
                        if not any(
                            p.lower().endswith(".shp") for p in archive.namelist()
                        ):
                            raise HTTPException(
                                415,
                                "Only Shapefile ZIP collections are supported. Extract GeoTIFFs before uploading.",
                            )
                except BadZipFile:
                    raise HTTPException(415, "Expected a Shapefile ZIP archive.")
            row = Dataset(
                project_id=project_id,
                filename=name,
                source=source,
                format=fmt,
                attributes=attrs,
                **info,
            )
            return inspect(row, db, False)
        except Exception:
            db.rollback()
            storage.delete(info["path"])
            raise

    @router.post("/projects/{project_id}/occurrences", status_code=201)
    def occurrences_import(
        spec: occurrences.Search,
        project_id: str = Depends(project),
        db: Session = db_dependency,
    ) -> DatasetView:
        stream, attrs = occurrences.acquire(spec)
        return register(
            db,
            project_id,
            f"gbif-{attrs['accession']}.json",
            stream,
            sources.GBIF + "search",
            attrs,
        )

    @router.get("/datasets")
    def datasets(
        archived: bool = False,
        project_id: str | None = None,
        db: Session = db_dependency,
    ) -> list[DatasetView]:
        query = select(Dataset).order_by(Dataset.created_at.desc())
        if project_id:
            query = query.where(Dataset.project_id == project_id)
        return [
            d
            for d in db.scalars(query)
            if bool(d.attributes.get("archived_at")) == archived
        ]

    @router.post("/projects/{project_id}/datasets", status_code=201)
    def upload(
        file: UploadFile,
        source: str = Form(max_length=500),
        species: str = Form("", max_length=150),
        assembly: str = Form("", max_length=150),
        accession: str = Form("", max_length=200),
        licence: str = Form("", max_length=500),
        doi: str = Form("", max_length=200),
        origin: Literal["synthetic", "observed", "unverified"] = Form("unverified"),
        molecule: Literal["auto", "DNA", "RNA", "protein"] = Form("auto"),
        project_id: str = Depends(project),
        db: Session = db_dependency,
    ) -> DatasetView:
        name = Path((file.filename or "").replace("\\", "/")).name
        if not source.strip() or not name or len(name) > 255 or not name.isprintable():
            raise HTTPException(422, "Supply a filename and data source.")
        return register(
            db,
            project_id,
            name,
            file.file,
            source.strip(),
            {
                "species": species.strip(),
                "assembly": assembly.strip(),
                "licence": licence.strip(),
                "accession": accession.strip(),
                "doi": doi.strip(),
                "molecule": molecule,
                "origin": origin,
                "label": (
                    genotypes.SYNTHETIC
                    if format_of(name) in genotypes.FORMATS
                    else "DEMO / SYNTHETIC DATA"
                )
                if origin == "synthetic"
                else None,
            },
        )

    @router.post("/projects/{project_id}/synthetic-panel", status_code=201)
    def generate(
        project_id: str = Depends(project),
        db: Session = db_dependency,
        seed: int = Query(42, ge=0, le=2147483647),
    ) -> DatasetView:
        return register(
            db,
            project_id,
            f"synthetic-panel-{seed}.vcf",
            io.BytesIO(genotypes.synthetic(seed)),
            genotypes.SYNTHETIC,
            {
                "origin": "synthetic",
                "label": genotypes.SYNTHETIC,
                "assembly": "GeneArk-Demo-1",
                "seed": seed,
                "generator": "GeneArk independent diploid markers v1",
            },
        )

    @router.get("/datasets/{dataset_id}")
    def detail(row: Dataset = row_dependency) -> DatasetView:
        return row

    @router.get("/datasets/{dataset_id}/download")
    def download(row: Dataset = row_dependency):
        with location(row).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != row.sha256:
                raise HTTPException(409, "Stored file checksum mismatch.")
        return FileResponse(
            location(row),
            filename=row.filename,
            media_type="application/octet-stream",
            headers={"X-Content-Type-Options": "nosniff"},
        )

    @router.post("/datasets/{dataset_id}/validate")
    def validate(
        row: Dataset = row_dependency, db: Session = db_dependency
    ) -> DatasetView:
        if row.attributes.get("archived_at"):
            raise HTTPException(409, "Restore the dataset before validating.")
        return inspect(row, db, True)

    @router.post("/datasets/{dataset_id}/archive")
    def archive(
        restore: bool = False,
        row: Dataset = row_dependency,
        db: Session = db_dependency,
    ) -> DatasetView:
        row.attributes = {
            **row.attributes,
            "archived_at": None
            if restore
            else row.attributes.get("archived_at") or qc.now(),
        }
        db.commit()
        return row

    @router.get("/sources/{provider}")
    def lookup(provider: sources.Provider, search: Annotated[sources.Search, Query()]):
        return sources.lookup(provider, search)

    @router.post("/projects/{project_id}/acquire", status_code=201)
    def acquire(
        spec: sources.Acquisition,
        project_id: str = Depends(project),
        db: Session = db_dependency,
    ) -> DatasetView:
        name, stream, attrs = sources.acquire(spec)
        return register(db, project_id, name, stream, attrs.pop("source"), attrs)

    return router
