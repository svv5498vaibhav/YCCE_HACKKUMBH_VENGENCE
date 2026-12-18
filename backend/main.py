from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import Depends, FastAPI, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_serializer
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .config import ROOT, DATA_DIR, DATABASE_URL
from .models import Project, Dataset
from .storage import DiskStorage



class ProjectInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    species: str = Field(default="", max_length=150)
    description: str = Field(default="", max_length=2000)


class Metadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime

    @field_serializer("created_at")
    def utc(self, value: datetime):
        return value.replace(tzinfo=timezone.utc).isoformat()


class ProjectView(ProjectInput, Metadata):
    pass


class DatasetView(Metadata):
    project_id: str
    filename: str
    format: str
    source: str
    sha256: str
    size_bytes: int


def create_app(data_dir: Path, url: str | None = None):
    engine = create_engine(url or f"sqlite:///{data_dir / 'geneark.sqlite3'}",
                           pool_pre_ping=True, hide_parameters=True)
    storage = DiskStorage(data_dir / "files")
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def enable_fk(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

    @asynccontextmanager
    async def lifespan(app):
        data_dir.mkdir(parents=True, exist_ok=True)
        try:
            if engine.dialect.name == "sqlite":
                config = Config(str(ROOT / "alembic.ini"))
                with engine.begin() as connection:
                    config.attributes["connection"] = connection
                    command.upgrade(config, "head")
            yield
        finally:
            engine.dispose()

    api = FastAPI(title="GeneArk", lifespan=lifespan)
    api.add_middleware(CORSMiddleware,
                       allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    def session():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    @api.exception_handler(SQLAlchemyError)
    async def db_error(request, exc):
        return JSONResponse({"detail": "Database unavailable"}, status_code=503)

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/health/ready")
    def ready(db: Session = Depends(session)):
        db.execute(select(Project.id).limit(1))
        return {"status": "ok", "database": engine.dialect.name}

    @api.get("/api/projects")
    def projects(db: Session = Depends(session)) -> list[ProjectView]:
        return list(db.scalars(select(Project).order_by(Project.created_at.desc())))

    @api.post("/api/projects", status_code=201)
    def create(payload: ProjectInput, db: Session = Depends(session)) -> ProjectView:
        project = Project(**payload.model_dump())
        db.add(project)
        db.commit()
        return project

    @api.get("/api/projects/{project_id}")
    def project(project_id: str, db: Session = Depends(session)) -> ProjectView:
        row = db.get(Project, project_id)
        if row is None:
            raise HTTPException(404, "Project not found")
        return row

    @api.get("/api/datasets")
    def datasets(db: Session = Depends(session)) -> list[DatasetView]:
        return list(db.scalars(select(Dataset).order_by(Dataset.created_at.desc())))

    @api.post("/api/projects/{project_id}/datasets", status_code=201)
    def upload(project_id: str, file: UploadFile, source: str = Form(max_length=500),
               db: Session = Depends(session)) -> DatasetView:
        project(project_id, db)
        name = Path(file.filename or "").name
        if not source.strip() or not name or len(name) > 255:
            raise HTTPException(422, "Supply a filename and data source")
        info = storage.save(file.file)
        try:
            if not info["size_bytes"]:
                raise HTTPException(422, "File is empty")
            row = Dataset(project_id=project_id, filename=name, source=source.strip(),
                          format=Path(name.lower().removesuffix(".gz")).suffix.lstrip(".") or "unknown",
                          **info)
            db.add(row)
            db.commit()
        except Exception:
            storage.delete(info["path"])
            raise
        return row

    return api


app = create_app(DATA_DIR, DATABASE_URL)
