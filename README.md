# GeneArk

Local project and dataset management for genetic rescue and rewilding studies. Use the dashboard to create studies, record species, attach files and review source information and checksums.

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

Open [Projects](http://127.0.0.1:5173/projects) or the [API reference](http://127.0.0.1:8000/docs). Use Ctrl+C in each terminal to stop. SQLite migrations run during API startup. The default setup requires no environment file, credentials, worker, Docker or scientific packages.

This is a single-user development service with no authentication. Keep it on loopback and use non-sensitive data.

- [Configuration and verification](docs/SETUP.md)
- [Scientific notes](docs/SCIENTIFIC_NOTES.md)
- [Development status](DEVELOPMENT_STATUS.md)
- [Data readiness](DATA_READINESS.md)
- [Implementation log](IMPLEMENTATION_LOG.md)
