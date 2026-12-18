"""Run from the repository root with python -m scripts.export_contracts."""
import json
from pathlib import Path

from shared.contracts import AnalysisContext, AnalysisResult


def render(model: type[AnalysisContext] | type[AnalysisResult]) -> str:
    return json.dumps(model.model_json_schema(), indent=2) + "\n"


if __name__ == "__main__":
    for model in (AnalysisContext, AnalysisResult):
        Path("shared", f"{model.__name__}.schema.json").write_text(render(model), encoding="utf-8")
