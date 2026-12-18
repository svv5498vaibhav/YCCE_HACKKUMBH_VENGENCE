# Runtime and verification

Follow the [quick start](../README.md) from the repository root. The locked Python packages reflect Windows and Python 3.14. For another supported Python environment, resolve backend/requirements.txt in an isolated environment. The frontend uses npm's committed lockfile.

## Configuration

Copy .env.example to .env only to override defaults. Restart both processes after changes. Keep credentials out of VITE_ variables because those are visible to the browser.

| Setting | Meaning |
| --- | --- |
| DATA_DIR | Directory for files and the default SQLite database. Relative paths start at the repository root. Use data/ or a directory outside version control. |
| GENEARK_ACCESS_KEY | Optional local workspace key. Use a random ASCII value and the same hostname on both servers. The browser receives an HttpOnly SameSite Strict cookie after unlock. Sessions are process-local. Keep a single API worker. |
| DATABASE_URL | Empty selects SQLite. A configured PostgreSQL instance uses the SQLAlchemy postgresql+psycopg scheme. |
| VITE_API_URL | API origin without a trailing slash. Defaults to http://127.0.0.1:8000. |
| SNPEFF_JAR, AZIMUTH_MODEL | Optional local paths for the inventory script. |
| MAXENT_JAR | Trusted [MaxEnt](ECOLOGY.md) archive used by the ecology service. Defaults to tools/maxent.jar. Requires Java on PATH. |

CORS allows localhost and 127.0.0.1 on port 5173. Vite stops if that port is occupied. Use the documented API port or change VITE_API_URL and restart Vite. If the backend fails to start, check directory permissions and the database setting. Stop the API before making a consistent backup of the entire local data directory.

## Checks

Run these in PowerShell with the app running.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/health/ready
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe scripts\check_tools.py
npm.cmd --prefix frontend run build
```

Liveness reports ok. Readiness reads the projects table and returns the database dialect. The current migration should be 0001. Tests use temporary directories and synthetic bytes.

The default tests are offline. To run the optional live checks from PowerShell, use the following commands. They contact NCBI, Ensembl, GBIF and ENA with fixed public queries. The test database and downloaded files stay in a temporary test directory.

```powershell
$env:GENEARK_ONLINE = "1"
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:GENEARK_ONLINE
```

For a manual check, create a named project, add a small test file with a source, refresh, then reopen the project from the list. Compare the displayed digest with PowerShell Get-FileHash using SHA256. These manual actions create persistent records.

## PostgreSQL and production target

For a dedicated empty PostgreSQL database, configure DATABASE_URL privately in .env, then run the following before starting the API. SQLAlchemy uses psycopg 3. Switching URLs selects a different database and does not transfer existing records.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
```

Back up existing databases before upgrading. Apply production migrations once during deployment. Target PostgreSQL for relational metadata, shared durable file storage, Redis as broker and Celery workers for long-running jobs. Implement access control, upload quotas, retention, backups, worker isolation and monitoring before deployment. The current implementation has no broker, workers or public deployment configuration.
