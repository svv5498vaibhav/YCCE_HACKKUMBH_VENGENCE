import json
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from api.models.collections import COLLECTIONS
from scripts.export_contracts import render
from shared.contracts import AnalysisContext, AnalysisResult, FileReference, Module
from worker.runner import ENGINES, run_task


def test_examples_and_engines(tmp_path):
    examples = json.loads(Path("fixtures/queued.json").read_text())
    seen = set()
    for example in examples:
        context = AnalysisContext.model_validate(example["context"])
        queued = AnalysisResult(runId=context.runId, module=context.module)
        assert queued.model_dump() == example["result"]
        result = run_task(context, tmp_path)
        assert result.state == "blocked"
        assert result.errors and all(value is None for value in result.metrics.values())
        assert not result.artifacts
        assert result.elapsedMs >= 0
        seen.add(context.module)
    assert set(ENGINES) == seen == set(get_args(Module))


def test_contract_exports():
    for model in (AnalysisContext, AnalysisResult):
        assert Path(f"shared/{model.__name__}.schema.json").read_text() == render(model)


def test_collection_schemas():
    assert len(COLLECTIONS) == 13
    for model, identifier in COLLECTIONS.values():
        assert identifier in model.model_json_schema()["required"]


@pytest.mark.parametrize("bad", [{"metrics": {"absent": None}}, {"state": "done"}, {"module": "other"}, {"elapsedMs": -1},
                                 {"schemaVersion": 2}, {"runId": "../outside"}])
def test_result_validation(bad):
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate({"runId": "r1", "module": "habitat", **bad})


@pytest.mark.parametrize("path", ["/absolute", "../escape", "C:/unsafe", "uploads/../file"])
def test_storage_refs(path):
    with pytest.raises(ValidationError):
        FileReference(artifactId="file", path=path, mediaType="text/plain", sizeBytes=0, sha256="0"*64)
