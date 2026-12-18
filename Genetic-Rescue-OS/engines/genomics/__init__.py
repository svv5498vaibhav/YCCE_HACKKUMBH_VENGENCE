from pathlib import Path

from shared.contracts import AnalysisContext, AnalysisResult


def analyze(context: AnalysisContext, output_dir: Path) -> AnalysisResult:
    return AnalysisResult(
        runId=context.runId, module="genomics", state="blocked",
        metrics={"identity": None},
        errors=["The genomics engine is not implemented yet."],
    )
