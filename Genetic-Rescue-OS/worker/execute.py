"""Child process for one module. Only the validated response goes to stdout."""
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

from api.services.storage import digest, private_path
from shared.contracts import AnalysisContext, AnalysisResult
from worker.runner import run_task


def execute(message):
    context = AnalysisContext.model_validate(message["context"])
    storage = Path(message["storage"])
    data = Path(message["data"])
    reason = None
    for file in context.inputs:
        path = private_path(storage, file.path)
        if not path.is_file() or path.stat().st_size != file.sizeBytes or digest(path) != file.sha256:
            reason = "Private input is missing or changed since registration."
            break
    if context.module == "habitat":
        if not context.datasetIds:
            reason = "No compatible regional package selected."
        for dataset in context.parameters["datasets"]:
            path = private_path(data, dataset["file"])
            if not path.is_file() or digest(path) != dataset["sha256"]:
                reason = "Frozen regional dataset is missing or has changed."
                break
    if reason:
        return AnalysisResult(runId=context.runId, module=context.module,
                              state="blocked", errors=[reason],
                              metrics={"suitableAreaKm2": None} if context.module == "habitat" else {})
    result = run_task(context, storage, message["attempt"])
    output = private_path(storage, f"results/{context.runId}/{context.module}/{message['attempt']}")
    for file in result.artifacts:
        path = private_path(storage, file.path)
        if (not path.is_relative_to(output) or not path.is_file()
                or path.stat().st_size != file.sizeBytes or digest(path) != file.sha256):
            raise ValueError("Invalid module output reference")
    return result


if __name__ == "__main__":
    message = json.load(sys.stdin.buffer)
    with redirect_stdout(sys.stderr):
        response = execute(message)
    sys.stdout.buffer.write(response.model_dump_json().encode())
