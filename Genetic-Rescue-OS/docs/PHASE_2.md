# Register inputs and run a case

## Local path

1. Start MongoDB, Uvicorn and Vite as described in the [README](../README.md). Start the independent worker in another terminal.
2. Create a guest case. Set the focal species and study area to match a local package if you intend to use one. Save edits before uploading.
3. In **Genome**, select one FASTA file for A and one for B. Enter sources, review the filenames and use **Swap roles** if needed. The sources move with their files.
4. Choose **Register files**. Compare the server receipt with the originals. In PowerShell, `Get-FileHash -Algorithm SHA256 -LiteralPath .\example.fa` prints the digest.
5. Select compatible regional packages or continue without one. **Apply judge preset** sets 12 founders, 50 generations, 50 trials, seed 628 and temperature changes of 0 °C and +2.5 °C. You can edit generations (50–100), trials (1–10,000) and the seed (0–2,147,483,647).
6. Review the active settings and choose **Run analysis**. Results polls every two seconds while queued or running. Switch snapshots using **Select run**. The module filter and page controls apply only to this run. Navigation cancels pending requests.
7. **Rerun these inputs** requests the same fingerprint with a new run ID, even if a newer pair was uploaded. Changed case details or package versions require review in Genome. **Configure another run** opens the current pair and default settings.

The worker executes the real dispatcher. The scientific engines are still stubs. A blocked response has a reason, no invented measurements and an unevaluated verdict. Upload acceptance checks file format and storage only.

## Private storage

The default limit is 10 MiB (10,485,760 bytes) per file. The multipart stream is capped at twice that limit plus 16 KiB for envelope overhead. Accepted extensions are .fa, .fas, .fna and .fasta. Each upload must have one plain ASCII record with a nonempty header and sequence letters. This is a basic format check. Biological validity, record correspondence and scientific evidence remain unverified.

Raw client filenames are receipt labels only. Files are created exclusively using generated identifiers below `STORAGE_DIR/uploads/<caseId>/`. Replacing a pair creates two new records. The case points to its most recent pair. Earlier snapshots retain their own references. Uploads, manifests and output directories are outside the web root and ignored by Git. The API exposes no raw file-serving route.

Access expires with the guest. The worker checks expired guest input records once a minute and removes matching generated uploads. If it is offline, files remain private on disk until cleanup resumes. MongoDB TTL indexes expire sessions, cases and runs. Future generated outputs require a separate retention policy. No scientific output files are produced by the current engines.

## Local package manifests

Place one UTF-8 JSON object per file under `DATA_DIR/manifests/*.json`. The `file` key points to a regular file below the private data root using forward slashes. Do not include secrets or signed URLs. Use an independent dataset ID for each version that must remain available. The following structural example intentionally has no installed package. Replace all metadata, size and digest with your own verified values before use.

```json
{
  "datasetId": "example_region_v1",
  "file": "habitat/example.bin",
  "source": "Local test fixture",
  "version": "1",
  "citation": "Synthetic registration example",
  "date": "2026-01-01",
  "licence": "Test use only",
  "units": "degrees Celsius",
  "region": "Example region",
  "focalSpecies": "Example species",
  "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "sizeBytes": 1,
  "synthetic": true
}
```

Run `.\.venv\Scripts\python.exe -m scripts.import_datasets` to refresh the registry. The dataset endpoint also scans manifests. Missing files and removed manifests appear as missing. Mismatched checksums or sizes, unsafe paths, duplicate IDs and incompatible species or regions cannot be selected. Matching uses case-insensitive equality, with no fuzzy matching or species substitution. Invalid manifests produce a warning. Only local files are read.

A snapshot records metadata, version, size and SHA-256. The worker checks the actual data before habitat dispatch. It does not archive a second copy of regional data. Preserve original package files if you want to run them again.

## Queue and recovery

```powershell
.\.venv\Scripts\python.exe -m worker
```

Use `--once` to process at most one eligible job. The continuous worker polls MongoDB once per second while idle. It claims a whole run with a single atomic update and a random worker and claim identity. One run document holds the immutable snapshot and per-module progress. The existing unique runId index deduplicates submissions without a separate queue transaction.

Each module executes in a Python child process. The parent enforces `WORKER_TIMEOUT_SECONDS` (60 by default). A timeout fails that module and preserves prior responses. Every write checks the worker ID, claim ID, running state and unexpired lease. Each lease lasts one module timeout plus ten seconds and renews before each module. An interrupted claim can be recovered up to `WORKER_MAX_ATTEMPTS` total claims (default 3). New attempts skip persisted responses and write to independent output paths. Exhaustion marks the run failed. A failed module takes precedence over blocked when aggregating execution status. An execution state never implies scientific acceptance.

If the queue waits more than five seconds, the interface suggests checking the worker. This is a delay warning, not a determination that the worker is offline. Restart the worker to consume pending work. The API and UI do not run jobs themselves.
