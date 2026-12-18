"""MongoDB business fields. MongoDB assigns its own internal _id."""
from datetime import UTC, datetime
from typing import Literal

from pydantic import AwareDatetime, Field

from shared.contracts import (
    AnalysisResult, Contract, Identifier, Module, State,
)


class Document(Contract):
    createdAt: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))


class User(Document):
    userId: Identifier
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Session(Document):
    sessionId: Identifier
    ownerId: Identifier
    csrfToken: Identifier
    expiresAt: AwareDatetime


class Species(Document):
    speciesId: Identifier
    scientificName: str = Field(min_length=1)


class Task(Document):
    taskId: Identifier
    runId: Identifier
    module: Module
    state: State = "queued"


class GenomeResult(AnalysisResult):
    module: Literal["genomics"] = "genomics"


class SafetyAudit(AnalysisResult):
    module: Literal["safety"] = "safety"


class PopulationResult(AnalysisResult):
    module: Literal["population"] = "population"


class HabitatResult(AnalysisResult):
    module: Literal["habitat"] = "habitat"


class Report(Document):
    reportId: Identifier
    projectId: Identifier
    runId: Identifier
    artifactId: Identifier
    format: Literal["pdf", "markdown"]
