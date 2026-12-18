"""Public Python interface shared by API, workers and engines."""
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, field_validator, model_validator

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]
Module = Literal["genomics", "safety", "population", "habitat"]
State = Literal["queued", "running", "complete", "failed", "blocked"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    @model_validator(mode="before")
    @classmethod
    def finite_json(cls, value):
        # Check before JsonValue can coerce a non-finite number to another type.
        if isinstance(value, dict):
            json.dumps(value, allow_nan=False, default=str)
        return value


class FileReference(Contract):
    artifactId: Identifier
    path: str = Field(min_length=1)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    sizeBytes: int = Field(ge=0)
    mediaType: str = Field(min_length=1)
    metadata: dict[str, JsonValue] = Field(default_factory=dict)

    @field_validator("path")
    @classmethod
    def relative_path(cls, value: str) -> str:
        if (PureWindowsPath(value).anchor or "\\" in value or ":" in value
                or any(p in ("", ".", "..") for p in value.split("/"))
                or PurePosixPath(value).is_absolute()):
            raise ValueError("Expected a relative storage path with forward slashes")
        return value


class AnalysisContext(Contract):
    runId: Identifier
    projectId: Identifier
    module: Module
    datasetIds: list[Identifier] = Field(default_factory=list)
    inputs: list[FileReference] = Field(default_factory=list)
    parameters: dict[str, JsonValue] = Field(default_factory=dict)


class AnalysisResult(Contract):
    schemaVersion: Literal[1] = 1
    runId: Identifier
    module: Module
    state: State = "queued"
    metrics: dict[str, JsonValue] = Field(default_factory=dict)
    artifacts: list[FileReference] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    elapsedMs: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def explain_nulls(self):
        if any(v is None for v in self.metrics.values()) and not (self.warnings or self.errors):
            raise ValueError("Explain missing measurements in warnings or errors")
        return self


class Engine(Protocol):
    def analyze(self, context: AnalysisContext, output_dir: Path) -> AnalysisResult: ...
