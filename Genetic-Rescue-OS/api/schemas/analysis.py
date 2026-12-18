from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, StrictBool, StrictInt, StringConstraints, field_validator

from api.schemas.cases import CaseView
from api.schemas.documents import Document
from shared.contracts import AnalysisResult, Contract, FileReference, Identifier, Module, State

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
Digest = Annotated[str, StringConstraints(pattern="^[0-9a-f]{64}$")]
MODULES: tuple[Module, ...] = ("genomics", "safety", "population", "habitat")


class Manifest(Contract):
    datasetId: Identifier
    source: Label
    version: Label
    citation: Label
    date: date
    licence: Label
    units: Label
    region: Label
    focalSpecies: Label
    sha256: Digest
    sizeBytes: StrictInt = Field(gt=0)
    synthetic: StrictBool
    file: Label


class Dataset(Manifest):
    status: Literal["available", "missing", "incompatible"]
    reason: str | None = None


class Receipt(Document):
    artifactId: Identifier
    pairId: Identifier
    filename: Label
    role: Literal["A", "B"]
    source: Label
    sizeBytes: int = Field(gt=0)
    sha256: Digest


class Upload(Receipt):
    caseId: Identifier
    ownerId: Identifier
    path: str
    expiresAt: AwareDatetime


class Parameters(Contract):
    founders: Literal[12] = 12
    generations: StrictInt = Field(default=50, ge=50, le=100)
    trials: StrictInt = Field(default=50, ge=1, le=10000)
    seed: StrictInt = Field(default=628, ge=0, le=2147483647)
    warmingC: tuple[float, float] = (0.0, 2.5)

    @field_validator("warmingC")
    @classmethod
    def fixed_scenarios(cls, value):
        if value != (0.0, 2.5):
            raise ValueError("Use baseline and +2.5 degrees Celsius")
        return value


class RunRequest(Contract):
    pairId: Identifier
    expectedFingerprint: Digest | None = None
    datasetIds: list[Identifier] = Field(default_factory=list, max_length=20)
    parameters: Parameters = Field(default_factory=Parameters)

    @field_validator("datasetIds")
    @classmethod
    def distinct(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Duplicate dataset")
        return sorted(value)


class Snapshot(Contract):
    case: CaseView
    files: list[Receipt]
    datasets: list[Dataset]
    parameters: Parameters


class AnalysisRun(Document):
    runId: Identifier
    ownerId: Identifier
    caseId: Identifier
    expiresAt: AwareDatetime
    snapshot: Snapshot
    fingerprint: Digest
    inputs: list[FileReference]
    state: State = "queued"
    attempts: int = 0
    workerId: str | None = None
    claimId: str | None = None
    leaseUntil: AwareDatetime | None = None
    warnings: list[str] = Field(default_factory=list)
    results: dict[Module, AnalysisResult] = Field(default_factory=dict)
    verdict: Literal["unevaluated"] = "unevaluated"
