from pathlib import Path

from shared.contracts import AnalysisContext, AnalysisResult


def analyze(context: AnalysisContext, output_dir: Path) -> AnalysisResult:
    return AnalysisResult(
        runId=context.runId, module="habitat", state="blocked",
        metrics={"suitableAreaKm2": None},
        errors=["The habitat engine is not implemented yet."],
    )
