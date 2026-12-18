from api.schemas import documents as docs
from api.schemas.cases import Case
from api.schemas.analysis import AnalysisRun, Dataset, Upload

# A unique index also creates each empty collection on first startup.
COLLECTIONS = {
    "users": (docs.User, "userId"),
    "sessions": (docs.Session, "sessionId"),
    "cases": (Case, "caseId"),
    "species": (docs.Species, "speciesId"),
    "datasets": (Dataset, "datasetId"),
    "analysisRuns": (AnalysisRun, "runId"),
    "tasks": (docs.Task, "taskId"),
    "genomeResults": (docs.GenomeResult, "runId"),
    "safetyAudits": (docs.SafetyAudit, "runId"),
    "populationResults": (docs.PopulationResult, "runId"),
    "habitatResults": (docs.HabitatResult, "runId"),
    "reports": (docs.Report, "reportId"),
    "artifacts": (Upload, "artifactId"),
}
