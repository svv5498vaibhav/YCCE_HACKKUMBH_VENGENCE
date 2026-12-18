# Genetic Rescue OS

HackKumbh 2026 · SDG-02 · Phase 2

Open [Judge Demo](http://localhost:5173/), choose **Start Judge Demo**, enter case details and save. Register two private FASTA files in **Genome**, review regional packages and assumptions, then choose **Run analysis**. Use **Results** to inspect each snapshot. The queue is operational. Scientific engines return blocked with reasons. See [registration, manifests and repeatable runs](docs/PHASE_2.md).

Guest access lasts two hours by default. Set `DEMO_TTL_SECONDS` in the root environment to change it (1–86400 seconds). Logging out revokes access immediately. Guest documents and cases are scheduled for deletion at the original expiry. Use separate browser profiles for independent judges. Tabs in a single profile share the session cookie.

## Windows quick start

Use PowerShell in the repository root. The local setup uses 64-bit Python 3.14, Node.js 24 with npm, Git and a running MongoDB service. Docker, MAFFT and external keys are optional for Judge Demo.

On the initialized machine, start the three processes below. For a new checkout or an upgrade from Phase 1, install the current dependencies first.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.check_config
npm.cmd --prefix web ci
Get-Service MongoDB
```

If the service is stopped, use `Start-Service MongoDB` from an elevated PowerShell session. A blank `MONGODB_URI` uses `mongodb://127.0.0.1:27017`. The API creates empty collections and unique indexes in `genetic_rescue_os` if missing. Use a dedicated development database. The account needs permission to create indexes. Keep credentials in the ignored root `.env` and restart both processes after changes.

### Terminal 1 · API

```powershell
Set-Location D:\GeneArk\Genetic-Rescue-OS
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir api --reload-dir shared
```

### Terminal 2 · web

```powershell
Set-Location D:\GeneArk\Genetic-Rescue-OS
npm.cmd --prefix web run dev
```

### Terminal 3 · worker

```powershell
Set-Location D:\GeneArk\Genetic-Rescue-OS
.\.venv\Scripts\python.exe -m worker
```

Open the [dashboard](http://localhost:5173/dashboard), [Swagger UI](http://localhost:8000/docs) or [health endpoint](http://localhost:8000/api/health). Health covers the API and database. Use Ctrl+C in each terminal to stop. Queued jobs survive a worker restart.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.check_mongo
npm.cmd --prefix web run build
Invoke-RestMethod http://localhost:5173/api/health
```

The MongoDB check expects an initialized database. The final request requires both services. See [testing](docs/TESTING.md) for offline checks.

## Pending tools

- **Docker** · Install Docker Desktop with Linux containers and a working WSL 2 backend on Windows. Enable virtualization and ensure `docker compose version` succeeds. Keep the root `.env` file. Stop native web/API servers before running `docker compose config --quiet` and `docker compose up --build`. Compose uses a separate MongoDB volume, the same local data and storage directories, and the same web/API ports. Use `docker compose down` to stop it. This is a development configuration. It still needs a Docker runtime test.
- **MAFFT** · Install the Windows distribution from the [MAFFT project](https://mafft.cbrc.jp/alignment/software/windows.html). Extract the complete package and set `MAFFT_BIN` to the launcher path using forward slashes, or put the launcher on PATH. Check it with `& 'C:/path/to/mafft.bat' --version` using the actual launcher. The API image includes a Linux MAFFT package installation step. Phase 0 does not invoke MAFFT.

## Project map

| Path | Purpose |
| --- | --- |
| `web/src/` | React routes, layouts, UI components, hooks, services, types, store and utilities |
| `api/` | FastAPI routes, middleware, configuration, collection definitions, schemas and services |
| `worker/`, `engines/`, `shared/` | Dispatch, four blocked engine entry points and versioned contracts |
| `data/`, `storage/` | Local input datasets and generated files, ignored by Git |
| `reports/`, `fixtures/` | Future report code and contract examples |
| `tests/`, `scripts/` | Tests, JSON Schema export and live database check |
| `docs/`, `progress/` | Team references and handoff notes |

Read the [sprint plan](SPRINT.md), [team guide](docs/TEAM_GUIDE.md), [architecture](docs/ARCHITECTURE.md), [API contracts](docs/API_CONTRACTS.md), [database schema](docs/DATABASE_SCHEMA.md) and [data requirements](docs/DATA_REQUIREMENTS.md).
