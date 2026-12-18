"""Single-module entry point shared by direct tests and the leased worker."""
from pathlib import Path
from time import perf_counter

from engines import audit, genomics, habitat, population
from shared.contracts import AnalysisContext, AnalysisResult, Engine, Module

ENGINES: dict[Module, Engine] = {
    "genomics": genomics, "safety": audit, "population": population, "habitat": habitat,
}


def run_task(context: AnalysisContext, storage_dir: Path, attempt: str = "direct") -> AnalysisResult:
    started = perf_counter()
    output_dir = storage_dir / "results" / context.runId / context.module / attempt
    if not output_dir.resolve().is_relative_to(storage_dir.resolve()):
        raise ValueError("Unsafe output path")
    output_dir.mkdir(parents=True, exist_ok=True)
    raw = ENGINES[context.module].analyze(context, output_dir)
    result = AnalysisResult.model_validate(raw.model_dump() if isinstance(raw, AnalysisResult) else raw)
    if result.state in {"queued", "running"}:
        raise ValueError("Engine must return a terminal state")
    if (result.runId, result.module) != (context.runId, context.module):
        raise ValueError("Engine returned a different run or module")
    result.elapsedMs = round((perf_counter() - started) * 1000)
    return result
