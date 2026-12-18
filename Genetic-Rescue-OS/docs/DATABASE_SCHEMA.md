# MongoDB schema

The default development database is `genetic_rescue_os`. [Document models](../api/schemas/documents.py) and [case models](../api/schemas/cases.py) validate application data. The [collection registry](../api/models/collections.py) declares business keys. Each collection retains MongoDB's internal `_id`.

| Collection | Unique key | Other business fields |
| --- | --- | --- |
| users | userId | email |
| sessions | sessionId | ownerId, csrfToken, expiresAt |
| cases | caseId | ownerId, name, speciesA, livingRelativeB, focalSpecies, studyArea, updatedAt, expiresAt |
| species | speciesId | scientificName |
| datasets | datasetId | Local manifest, integrity status and reason |
| analysisRuns | runId | ownerId, caseId, snapshot, inputs, fingerprint, state, warnings, results, verdict, workerId, claimId, leaseUntil, attempts, expiresAt |
| tasks | taskId | runId, module, state |
| genomeResults | runId | AnalysisResult with module genomics |
| safetyAudits | runId | AnalysisResult with module safety |
| populationResults | runId | AnalysisResult with module population |
| habitatResults | runId | AnalysisResult with module habitat |
| reports | reportId | projectId, runId, artifactId, format (pdf or markdown) |
| artifacts | artifactId | ownerId, caseId, pairId, role, filename, source, private path, sha256, sizeBytes, expiresAt |

The server stores the SHA-256 digest of the random session cookie as `sessionId`. Each session has a new random `ownerId`. Queries check expiry against UTC even before MongoDB removes expired documents. TTL indexes cover session and case expiry. A compound index supports listing by owner and descending update time.

Cases reference the current input pair by activePairId. An empty legacy projects collection may still exist on Phase 0 installations. Runs double as the durable queue, with embedded module responses. The tasks and module-specific result collections are reserved. The worker uses the claim ID to fence writes and separate output directories. Run expiry uses a TTL index and expired upload cleanup is performed by the worker. See [Phase 2](PHASE_2.md).

Store file bytes under `STORAGE_DIR`. Use the same artifact ID and checksum wherever a file is referenced. See [data requirements](DATA_REQUIREMENTS.md). Startup creates missing indexes without deleting or replacing existing data. If a unique index cannot be created, review permissions, duplicate identifiers and index conflicts before retrying. Run `.\.venv\Scripts\python.exe -m scripts.check_mongo` for a read-only check.
