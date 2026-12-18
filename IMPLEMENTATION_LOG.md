# Implementation log

## Phase 7 · 19 December 2026

1. Replaced the Reports placeholder with project-specific navigation, status, verified run counts, Plotly summaries and Markdown downloads. Reused saved Leaflet overlays and existing scientific reports.
2. Added optional shared-key access, local host and origin checks, dataset and habitat download integrity checks, synthetic labels and project-aware links. Filtered provenance history to completed comparisons and exposed failed jobs without counting incomplete results.
3. Added isolated request benchmarks, pytest XML and build evidence, headless Edge smoke checks, SQLite schema and integrity checks and an automatic [evaluation](EVAL_REPORT.md). No model was substituted. CRISPR remains limited to provenance review.
4. Verified the active workspace is at Alembic head 0001. No schema change was required. Evaluation datasets and results are separate from the demo workspace.

## Phase 6 · 19 December 2026

1. Added GBIF species matching, bounded pagination, per-record QC and immutable input snapshots to dataset registration. Extended raster metadata and reused jobs, runs, file storage and results without a migration.
2. Imported three native-resolution WorldClim crops and 300 live Alpine ibex occurrences. Verified Java 26.0.1 and official MaxEnt 3.4.4. The runner checks fitted coefficients and prediction grids because a successful process exit alone proved insufficient.
3. Added spatial holdout, weighted fallback, +2.5°C and separate future projections, geodesic areas and independent demographic simulation. Added maps, charts, history and downloads.
4. Verified the production build and desktop and mobile layouts in Edge. API run 69d4b4e5-c575-4ab3-8391-0fc33139ccef and browser run 97170a88-adf5-4650-ba80-27ef6627888e reproduced the same areas. Checked each output digest, the temperature change against the source grid, unchanged NoData masks and stress minus current scores.

## Phase 5 · 19 December 2026

1. Installed the official PLINK 2 Windows binary under tools/plink2, verified its version, and added typed input validation, ploidy checks, PLINK output preservation, synchronous jobs and checksum-verified reports. No migration required.
2. Ran PLINK on 58 real Arabidopsis samples and 320 markers. Saved QC run d9986e5a-b53d-4474-8553-337117eb5e4c. The source and reproducible subset are documented in DATA_READINESS.md.
3. Verified theoretical Mendelian probabilities independently of random draws. Added a labelled synthetic generator and paired forward simulations with shared initial founders. Saved synthetic run d5ddf430-596a-4d5b-a3c9-b79131249236 used five replicates, seed 42, 50 generations and 48 individuals after generation zero.
4. The offline suite passed 47 tests with the separate online-source test skipped. Checked the production build, Alembic schema, dependencies, PLINK tables, parent selection, offspring draws, generation slider, JSON downloads, mobile layout and reopening stored reports.

## Phase 4 · Read-only provenance

1. Added a metadata report and CRISPR page for active FASTA datasets. Reused the storage checksum reader, recorded QC, project and run metadata. Matched existing comparisons by project, dataset ID and recorded digest.
2. Kept guide discovery, Azimuth scoring and Cas-OFFinder scanning unavailable. No models, weights, alternative scorers or scanners were installed or executed. No biological outputs were generated.
3. Verified 28 tests covering the application, datasets and provenance, including changed bytes, missing files, archived datasets and unavailable results. The production frontend build passed.

## Phase 3 · 19 December 2026

1. Reused project and dataset QC, disk storage, Job, AnalysisRun and Result. No schema changes. Implemented pairwise MAFFT, optional BLAST subject comparison and optional local SnpEff annotations. Added tool status, history, alignment preview, evidence grouping and downloads.
2. Downloaded the official Windows distribution with resumed transfers and validated archive integrity. The signed launcher passed Windows signature verification. The locally retained ZIP has SHA-256 `7c3a508c8512af04007d68019c6fbd4ff00d891244b58f87ec9aa0e53fbae8a7`. The installed tool reported 7.526. Installation is ignored by Git.
3. Ran the offline suite with 37 passing tests. The separate live-source test was skipped by default. Real MAFFT tests covered unseen inputs, substitutions, internal insertions and deletions, proteins, selected-region offsets, persistence and checksum checks. Optional tool parsers used synthetic outputs. The frontend production build and headless Edge submission, reload, download and small-screen checks passed.
4. Saved local run 638baf07-a4fc-4ab9-addc-8dfd7f19f21e for two public partial plant chloroplast records. MAFFT exited successfully. Alignment SHA-256 was `fe5937511dd9b42be892bc0eed684333ab58bb252946accdef353c80b46b8627`. See DEVELOPMENT_STATUS.md for the Part 4 handoff.

## Phase 2 · 19 December 2026

1. Extended the existing dataset and disk storage services. Used Dataset.attributes for provenance, archive state and the latest QC report. Recorded validation jobs in the existing jobs table. Alembic reported no schema changes.
2. Added Biopython, Requests, Rasterio, Pyogrio and Shapely. Implemented structural validators, live provider adapters, progress, dataset detail, downloads, archive and restore. Added WorldClim guidance and kept full assembly downloads on the NCBI site.
3. Verified all 27 offline tests and one opt-in online integration test. These cover valid and malformed files, compressed VCF, archive recovery, checksum changes, synthetic vector and raster fixtures, real provider responses and reopening a database containing the public reference.
4. In headless Edge, uploaded the real NC_000932.1 FASTA in a separate workspace, checked the report after reload, compared original and downloaded bytes, restored the archived record and imported it through NCBI search. Verified mobile width and desktop layout.
5. Imported one genuine reference into the local workspace with provider provenance. The checksum matched the independent upload. Synthetic fixtures remain outside the active workspace.

## 19 December 2026

1. Audited Windows NT 10.0 build 26300, Python 3.14.3, Node 24.16.0, npm 11.13.0 and Git 2.55.0. The user installation of Python was accessible outside the restricted shell.
2. Found 111 already staged deletions, an empty Git index and an empty biosis directory. The earlier Genetic-Rescue-OS application in HEAD used React, FastAPI and MongoDB. Its API, contract, guest case, run and structure tests were absent from the working tree. Left the staged changes untouched. Legacy regression coverage could not be established.
3. Checked the local PostgreSQL service with a password-free connection probe. No usable project configuration was present. Selected SQLite and local disk. Added SQLAlchemy metadata, an Alembic baseline, health and readiness checks, project APIs and dataset uploads.
4. Built the dashboard and navigation with React Router, a typed API client, project creation, detail pages, dataset registration, loading and error handling. Added a read-only tool inventory. Installed application and test dependencies only.
5. Generated the initial migration against a disposable database. Verified the initial local schema against the models before marking it at revision 0001. Fresh SQLite databases now apply the migration automatically.
6. Verified two pytest tests covering restart persistence, validation, unknown IDs, CORS, file integrity, empty upload cleanup, job states and provenance. Alembic reported no schema drift. TypeScript and Vite production build passed.
7. Inspected desktop and mobile views in headless Edge. Created and reopened a project, uploaded a synthetic fixture and reloaded its metadata against a separate temporary API. Rechecked the live workspace and both health endpoints. No sample projects were inserted in the default database.
