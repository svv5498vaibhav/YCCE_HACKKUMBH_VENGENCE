# GeneArk

Local project and dataset management for genetic rescue and rewilding studies. Create a project, then use **Datasets & QC → Add dataset** to upload a file or search a public provider. Open a dataset to inspect its checks, provenance and original bytes.

## Windows quick start

Use PowerShell in the repository root. The tested environment uses Python 3.14 and Node 24. The first three commands are only needed for a fresh checkout.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.lock
npm.cmd --prefix frontend ci
```

Start the API in one terminal.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Start the dashboard in another terminal from the same directory.

```powershell
npm.cmd --prefix frontend run dev
```

Open [Projects](http://127.0.0.1:5173/projects) or the [API reference](http://127.0.0.1:8000/docs). Use Ctrl+C in each terminal to stop. SQLite migrations run during API startup. The default setup requires no environment file, credentials, worker or Docker. When upgrading from phase one, rerun the pip install command and restart the backend for the new parsers and routes.

This is a single-user MVP. Keep it on loopback with non-sensitive data. By default any local client can access the workspace. Set GENEARK_ACCESS_KEY in the root .env for an optional shared key, restart the API and unlock via the UI. Use 127.0.0.1 for both servers. A restart invalidates the session. There are no individual accounts or per-user roles.

## Workflow and dependencies

Open [Reports](http://127.0.0.1:5173/reports) or select **Project dashboard & reports** inside a project. The dashboard links to each workflow, shows the latest job status and counts checksum-verified reports. Review dataset QC independently of job success. A finished validation can flag invalid data. Use the Markdown download for a project summary and the JSON downloads for full run evidence.

- Upload FASTA, FASTQ, VCF/VCF.GZ, compatible BCF2, BED, GFF3, GTF, CSV, TSV, JSON, GeoJSON, GeoPackage, zipped Shapefile sets and GeoTIFF. See [parser limits](docs/DATASETS.md). Mark synthetic files explicitly.
- Python requirements include [Biopython](https://biopython.org/download/), [GeoPandas](https://geopandas.org/en/stable/getting_started/install.html) and [Rasterio](https://rasterio.readthedocs.io/en/stable/installation.html). Run `.\.venv\Scripts\python.exe scripts\check_tools.py` to inspect optional local dependencies. Executables, models and input data are excluded from Git.
- For pairwise selected regions use [MAFFT](https://mafft.ddbj.nig.ac.jp/alignment/software/). [BLAST+](https://ftp.ncbi.nlm.nih.gov/blast/executables/blast+/LATEST/) and [SnpEff](https://pcingola.github.io/SnpEff/) are optional and missing here. Annotation also requires matching reference and database files. No VEP adapter or confirmed orthology is available. CRISPR is a read-only provenance review. No discovery, Azimuth prediction or Cas-OFFinder scan is performed.
- Use [PLINK 2](https://www.cog-genomics.org/plink/2.0/) with sampled diploid, biallelic autosomal SNPs. The custom inheritance demo uses independent loci. SLiM, msprime and tskit are absent. Use a declared-origin panel for breeding.
- Use [GBIF](https://www.gbif.org/) occurrences and manually imported, aligned [WorldClim](https://www.worldclim.org/data/worldclim21.html) grids. Install [Java](https://adoptium.net/) and the [AMNH MaxEnt JAR](https://biodiversityinformatics.amnh.org/open_source/maxent/) for genuine fitting. Missing prerequisites trigger the labelled range baseline. See the linked module guides for exact paths and environment variables.

## Evaluation

From the repository root with both servers running and the local demo workspace available, run

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate --online --browser
```

This regenerates [EVAL_REPORT.md](EVAL_REPORT.md). The evaluation creates a separate SQLite workspace under data/evaluations, runs pytest, builds the frontend, checks migrations, executes scientific requests, reopens the database and verifies reports. The browser option uses installed Edge via Playwright Core and expects the populated demo projects. The online option contacts the public providers. Omit either flag to skip those checks. VCF and climate benchmarks require the checksum-matched files listed in [data readiness](DATA_READINESS.md). Missing prerequisites are recorded. Fresh installations have no sample projects. Timings measure local requests, including file and database work.

## Three-minute demo

| Time | Show |
| --- | --- |
| 0:00–0:30 | Open Projects, choose Plant chloroplast comparison, inspect the dataset source and QC, then open its dashboard. |
| 0:30–1:00 | Open the saved MAFFT differences, explain region coordinates, then show the CRISPR provenance page and its unavailable analyses. |
| 1:00–1:35 | In Reports select Arabidopsis population panel for PLINK results. Switch explicitly to Synthetic population demo for offspring and 12-founder trajectories. |
| 1:35–2:30 | Select Alpine ibex habitat and open Ecology & Climate. Toggle Current, +2.5°C and Change. Show the threshold, missing cells and weak spatial holdout capture. |
| 2:30–3:00 | Return to the dashboard, download the project report and show the generated evaluation, blocked operations and local timings. |

## Guides

- [Configuration and verification](docs/SETUP.md)
- [Dataset workflow, sources and API](docs/DATASETS.md)
- [Comparative genomics, MAFFT setup and report interpretation](docs/COMPARISONS.md)
- [PLINK 2 setup, Mendelian breeding and 12-founder simulations](docs/POPULATION.md)
- [GBIF, WorldClim, MaxEnt and the +2.5°C stress test](docs/ECOLOGY.md)
- [Scientific notes](docs/SCIENTIFIC_NOTES.md)
- [Development status](DEVELOPMENT_STATUS.md)
- [Data readiness](DATA_READINESS.md)
- [Implementation log](IMPLEMENTATION_LOG.md)
