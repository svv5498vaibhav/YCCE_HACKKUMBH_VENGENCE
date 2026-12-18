from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from sqlalchemy import JSON, ForeignKey, String, Text, BigInteger
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Record(Base):
    __abstract__ = True
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class Project(Record):
    __tablename__ = "projects"
    name: Mapped[str] = mapped_column(String(120))
    species: Mapped[str] = mapped_column(String(150), default="")
    description: Mapped[str] = mapped_column(Text, default="")


class FileRecord(Record):
    __abstract__ = True
    filename: Mapped[str]
    path: Mapped[str] = mapped_column(unique=True)
    sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    attributes: Mapped[dict] = mapped_column(JSON, default=dict)


class Dataset(FileRecord):
    __tablename__ = "datasets"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    source: Mapped[str]
    format: Mapped[str]


class Status(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class Job(Record):
    __tablename__ = "jobs"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    dataset_id: Mapped[str | None] = mapped_column(ForeignKey("datasets.id"))
    task: Mapped[str]
    status: Mapped[Status] = mapped_column(default=Status.queued)
    error: Mapped[str | None]
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class AnalysisRun(Record):
    __tablename__ = "analysis_runs"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    tool: Mapped[str]
    tool_version: Mapped[str]
    parameters: Mapped[dict] = mapped_column(JSON, default=dict)
    # Snapshot of input IDs, hashes, reference versions and execution environment.
    provenance: Mapped[dict] = mapped_column(JSON)


class Result(FileRecord):
    __tablename__ = "results"
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id"), index=True)
    kind: Mapped[str]
