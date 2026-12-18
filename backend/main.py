import os
import secrets
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_serializer
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .comparisons import comparison_router
from .config import DATA_DIR, DATABASE_URL, ROOT
from .datasets import dataset_router
from .ecology import ecology_router
from .evidence import evidence_router
from .models import Project
from .population import population_router
from .reports import report_router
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
        return value.replace(tzinfo=UTC).isoformat()


class ProjectView(ProjectInput, Metadata):
    pass


def create_app(data_dir: Path, url: str | None = None, access_key: str = ""):
    engine = create_engine(
        url or f"sqlite:///{data_dir / 'geneark.sqlite3'}",
        pool_pre_ping=True,
        hide_parameters=True,
    )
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
    origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
    token = secrets.token_urlsafe(32)

    @api.middleware("http")
    async def workspace_access(request: Request, call_next):
        origin = request.headers.get("origin")
        if (
            origin
            and origin not in origins
            and origin != str(request.base_url).rstrip("/")
        ):
            return JSONResponse({"detail": "Untrusted origin"}, 403)
        if (
            access_key
            and request.url.path not in {"/health", "/health/ready", "/session"}
            and not secrets.compare_digest(
                request.cookies.get("geneark", "").encode(), token.encode()
            )
        ):
            return JSONResponse({"detail": "Unlock this local workspace."}, 401)
        return await call_next(request)

    @api.get("/session")
    def session_check(request: Request):
        return {
            "locked": bool(
                access_key
                and not secrets.compare_digest(
                    request.cookies.get("geneark", "").encode(), token.encode()
                )
            )
        }

    @api.post("/session")
    def unlock(request: Request, response: Response):
        if not access_key or not secrets.compare_digest(
            request.headers.get("X-Workspace-Key", "").encode(), access_key.encode()
        ):
            raise HTTPException(403, "Invalid workspace key.")
        response.set_cookie("geneark", token, httponly=True, samesite="strict")
        return {"locked": False}

    api.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Workspace-Key"],
    )
    api.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    def session():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    db_dep = Depends(session)

    @api.exception_handler(SQLAlchemyError)
    async def db_error(request, exc):
        return JSONResponse({"detail": "Database unavailable"}, status_code=503)

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/health/ready")
    def ready(db: Session = db_dep):
        db.execute(select(Project.id).limit(1))
        return {"status": "ok", "database": engine.dialect.name}

    @api.get("/api/projects")
    def projects(db: Session = db_dep) -> list[ProjectView]:
        return list(db.scalars(select(Project).order_by(Project.created_at.desc())))

    @api.post("/api/projects", status_code=201)
    def create(payload: ProjectInput, db: Session = db_dep) -> ProjectView:
        project = Project(**payload.model_dump())
        db.add(project)
        db.commit()
        return project

    @api.get("/api/projects/{project_id}")
    def project(project_id: str, db: Session = db_dep) -> ProjectView:
        row = db.get(Project, project_id)
        if row is None:
            raise HTTPException(404, "Project not found")
        return row

    api.include_router(dataset_router(session, storage))
    api.include_router(comparison_router(session, storage))
    api.include_router(evidence_router(session, storage))
    api.include_router(population_router(session, storage))
    api.include_router(ecology_router(session, storage))
    api.include_router(report_router(session, storage))

    return api


app = create_app(DATA_DIR, DATABASE_URL, os.getenv("GENEARK_ACCESS_KEY", ""))
