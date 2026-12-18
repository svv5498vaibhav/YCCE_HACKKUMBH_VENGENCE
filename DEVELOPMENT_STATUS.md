# Development status

Verified on 19 December 2026.

| Area | State |
| --- | --- |
| React, TypeScript, Vite, Tailwind | Development server and production build verified. Responsive dashboard, routing, search, grid and list views. |
| FastAPI and Pydantic | Live and ready endpoints, local CORS, typed client, create/list/detail and file registration verified. |
| SQLite and Alembic | Automatic local startup at revision 0001. Schema matches the SQLAlchemy models. |
| Datasets & QC | Upload progress, structural checks, revalidation, provenance, SHA-256, original downloads and reversible archive verified. |
| Public sources | Live NCBI, Ensembl, ENA and GBIF responses verified. WorldClim uses manual GeoTIFF import. |
| Jobs, analyses, results | QC runs inline and records a completed job even when the file fails checks. Analysis scheduling remains pending. |
| Comparative Genomics | Local MAFFT 7.526 verified for DNA and protein. Forward-only pairs, at most 10,000 residues each. Saved run history, difference table and downloads verified. |
| BLAST+ and SnpEff | Optional integrations implemented. Neither executable/database combination is available here. Parser fixtures passed. No live homology searches or consequence predictions were performed. |
| CRISPR | Read-only project and FASTA provenance, live integrity check, prior QC, matching comparison history and JSON download. Guide discovery, scoring and off-target searches are unavailable. |
| Population Genetics | Verified PLINK 2.0.0-b.1.6 execution on public Arabidopsis genotypes and labelled test data. Includes missingness, allele frequencies, heterozygosity, F estimates and exploratory PCA where applicable. |
| Breeding & Rescue | Independent-locus Mendelian simulator with theoretical probabilities, seeded offspring, exactly 12 founders, paired donor and random scenarios, generation charts and JSON reports. |
| Ecology & Climate | [Verified workflow](docs/ECOLOGY.md) with live GBIF, imported WorldClim GeoTIFFs, MaxEnt 3.4.4, labelled rule fallback, stress projections, Leaflet maps, Plotly summaries and saved downloads. |
| Reports | Verified project dashboard, workflow links, input QC and provenance, Plotly counts, job history, Markdown exports and links to saved result JSON. |
| PostgreSQL | Version 18 service accepting connections. Project credentials unavailable. Integration unverified. |
| Docker, Redis and Celery | Undetected in the inspected runtime. No local dependency on these services. |

The local app supports an optional shared key and rejects foreign browser origins. Access is open locally until a key is set. Individual user roles, permanent deletion, resumable upload and automated cleanup after a process crash are absent. Public-source searches are paginated. Local lists currently fetch all metadata. See [data readiness](DATA_READINESS.md) and [dataset limits](docs/DATASETS.md).

## Phase 7 integration

See [the generated module audit and benchmark results](EVAL_REPORT.md) for per-module classifications, input digests, measured operations and test outcomes. Jobs execute inline. A persisted report is counted only after its output files pass integrity checks. The dashboard exposes failed jobs separately. Input QC describes the last validation. Revalidate originals before reuse. No combined analysis transfers results between species or projects.

## Phase 6 verification

The API and headless Edge reproduced the same Alpine ibex results. The production frontend built with a size warning for the lazy-loaded ecology bundle. The backend suite passed 51 tests, including Java projections and missing-JAR behavior. The optional multi-provider network test was skipped. GBIF was checked independently online.

Local jobs execute inline. Future replacement layers and conditional population persistence have fixture coverage only. No future climate archive, demographic study or calibrated species thresholds were supplied. Check the [example and omissions](DATA_READINESS.md) before using these outputs.

## Part 4 handoff

Use [completed comparison reports](docs/COMPARISONS.md) from GET /api/comparisons/{id}. Preserve run and job linkage, ordered input dataset IDs and digests, selected regions, molecule, orientation, MAFFT version and alignment checksum. Confirm the current dataset state before reuse. Project-specific history is available at GET /api/comparisons?project_id=…

Alignment columns and local FASTA positions are one-based. Neither alone establishes a genomic coordinate. The demonstration has no verified genomic coordinates, functional predictions or orthology evidence. Do not promote terminal gaps to confirmed indels. Treat absent annotation as unknown.

## Part 4 scope

GET /api/crispr/datasets/{dataset_id}/report returns a metadata snapshot for an active FASTA dataset. Set download=true for a JSON attachment. The endpoint does not create jobs or analysis records. It reports unavailable analyses explicitly and emits no candidate, score or hit data. Source files remain unchanged.

## Phase 5 verification and handoff

The [population workflow](docs/POPULATION.md) is complete for the local demo scope. The offline suite passed 47 tests, including real VCF.GZ and BCF2 execution, 50 and 100 generations, reproducible seeds and missing data. The separate online-provider test is opt-in. The production frontend builds. Existing job and result tables are reused at migration 0001.

Use completed report IDs, source hashes, QC IDs, origin labels and model settings in later summaries. Keep synthetic and measured data separate. The public plant VCF has no declared assembly. Use the panel for within-file estimates only. SLiM, msprime and tskit were unavailable. Simulation reports identify the custom engine. No population viability or fitness conclusion follows from heterozygosity alone.
