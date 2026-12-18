# API and module contracts

Use `http://localhost:8000` directly or `/api` through Vite. [Swagger](http://localhost:8000/docs), [ReDoc](http://localhost:8000/redoc) and [OpenAPI JSON](http://localhost:8000/openapi.json) are available when Uvicorn is running.

| Request | HTTP | Body or meaning |
| --- | --- | --- |
| GET /api/health | 200 | `{"status":"ok","mongodb":"connected"}` |
| GET /api/health | 503 | `{"status":"degraded","mongodb":"disconnected"}` on ping failure, or `setup_failed` if index creation fails |
| GET /api/version | 200 | `{"name":"Genetic Rescue OS","version":"0.1.0","schemaVersion":1}` |
| POST /api/auth/demo | 201 | Requires `X-Requested-With: JudgeDemo`. Sets an HttpOnly cookie and returns `expiresAt` and `csrfToken`. An active session returns 409. |
| GET /api/auth/session | 200 | Returns the current expiry and CSRF token. |
| POST /api/auth/logout | 204 | Revokes the session and clears its cookie. |
| POST /api/cases | 201 | Creates a case and returns its public fields including `caseId`. |
| GET /api/cases | 200 | Returns this guest's cases, most recently edited first. |
| GET /api/cases/{caseId} | 200 | Opens one owned case. |
| PATCH /api/cases/{caseId} | 200 | Updates only supplied fields. |
| POST /api/cases/{caseId}/files | 201 | Multipart fields A and B, optional sourceA and sourceB. Returns pairId, files, notice and maxUploadBytes. |
| GET /api/cases/{caseId}/files | 200 | Latest registered receipt pair and file limit. |
| GET /api/datasets?caseId=… | 200 | Local package items and warnings. The optional owned case enables species and area checks. |
| POST /api/cases/{caseId}/runs | 202 | Returns runId. See below for idempotency. |
| GET /api/cases/{caseId}/runs | 200 | Case history, newest first. |
| GET /api/runs/{runId} | 200 | State, warnings, snapshot, fingerprint, recorded module states and separate verdict. |
| GET /api/runs/{runId}/results | 200 | Optional module, page (one-based), pageSize (1–100). Returns runId, page, pageSize, total and items. |
| Reserved groups | 501 | Error code `not_implemented`. |

Send the cookie with every protected request. Case writes and logout require the session's `X-CSRF-Token` header. Browser writes must come from the configured frontend or backend origin. Missing or expired sessions return 401, CSRF failures 403, and missing or foreign cases 404. Responses containing guest data are marked `no-store`.

Case payloads accept `name`, `speciesA`, `livingRelativeB`, `focalSpecies` and `studyArea`. Each is an optional trimmed string of up to 160 characters. Send an empty string to clear a value. Extra fields including `ownerId` return 422. The server supplies ownership, IDs and timestamps.

The reserved groups are `projects`, `genomics`, `safety`, `population`, `habitat` and `reports`. The web routes `/projects` and `/projects/new` use the cases API.

## Run submission

```json
{
  "pairId": "replace_with_receipt_pair_id",
  "datasetIds": [],
  "parameters": {"founders":12, "generations":50, "trials":50, "seed":628, "warmingC":[0,2.5]}
}
```

Send the active CSRF header on file and run writes. Use one `Idempotency-Key` per intentional submission, reusing it on retries. Keys are scoped to guest and case. Repeating a key with changed inputs returns 409. Omitting it deduplicates identical snapshots. For a deliberate repeat, send a fresh key and include the prior `expectedFingerprint` in the body to reject drift. Selected packages must pass integrity and case compatibility checks or the API returns 409. No package leaves habitat blocked. See [Phase 2](PHASE_2.md).

## Shared Python contract

```python
from pathlib import Path
from shared.contracts import AnalysisContext, AnalysisResult

def analyze(context: AnalysisContext, output_dir: Path) -> AnalysisResult:
    ...
```

Use [AnalysisContext](../shared/AnalysisContext.schema.json) for inputs. Provide `runId`, `projectId` and `module`. Optional lists `datasetIds` and `inputs` default to empty, and `parameters` is a JSON object. Each input and output file uses the same FileReference schema. The worker passes `STORAGE_DIR/results/<runId>/<module>/` as the output directory.

The [AnalysisResult](../shared/AnalysisResult.schema.json) example below represents scheduling only.

```json
{
  "schemaVersion": 1,
  "runId": "example-genomics",
  "module": "genomics",
  "state": "queued",
  "metrics": {},
  "artifacts": [],
  "warnings": [],
  "errors": [],
  "elapsedMs": null
}
```

| State | Meaning |
| --- | --- |
| queued | Awaiting work |
| running | Execution started |
| complete | Finished with verified outputs |
| failed | Execution encountered an error |
| blocked | A prerequisite or implementation is missing |

Preserve run and module identifiers. Unavailable measurements use null with warnings or errors explaining the reason. NaN and infinity are invalid. Module names are `genomics`, `safety`, `population` and `habitat`. The safety module maps to `engines/audit`. The context projectId carries the caseId. The worker appends a claim-specific directory to each module output path.

See [examples for every module](../fixtures/queued.json). Change the Python definitions in [shared/contracts.py](../shared/contracts.py) first. Regenerate both JSON Schemas with `.\.venv\Scripts\python.exe -m scripts.export_contracts`, then run tests and coordinate any breaking version change with all consumers.
