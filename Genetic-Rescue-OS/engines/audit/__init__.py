from pathlib import Path

from shared.contracts import AnalysisContext, AnalysisResult


def analyze(context: AnalysisContext, output_dir: Path) -> AnalysisResult:
    return AnalysisResult(
        runId=context.runId, module="safety", state="blocked",
        metrics={"auditFindings": None},
        errors=["The safety engine is not implemented yet."],
    )
