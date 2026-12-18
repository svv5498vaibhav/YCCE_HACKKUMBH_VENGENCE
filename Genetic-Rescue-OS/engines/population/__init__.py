from pathlib import Path

from shared.contracts import AnalysisContext, AnalysisResult


def analyze(context: AnalysisContext, output_dir: Path) -> AnalysisResult:
    return AnalysisResult(
        runId=context.runId, module="population", state="blocked",
        metrics={"lossProbability": None},
        errors=["The population engine is not implemented yet."],
    )
