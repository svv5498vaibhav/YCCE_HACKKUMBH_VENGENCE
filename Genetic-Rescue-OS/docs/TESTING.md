# Judge Demo verification

Run commands from the repository root in PowerShell. See the [startup guide](../README.md) for prerequisites.

## Automated checks

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix web run build
```

The Python suite checks the Phase 0 contracts and API alongside guest authentication, CSRF, ownership, partial updates, expiry and logout. Guest integration tests require MongoDB and create then remove a randomly named test database. They skip if MongoDB cannot be reached. Use a local development MongoDB instance. Check the pytest summary for skipped tests. The build runs TypeScript and Vite.

## Browser acceptance

With both servers running and Google Chrome installed, run the following optional smoke test. It uses two isolated browser contexts and creates temporary guest cases that expire normally.

```powershell
npm.cmd install --prefix .local --no-save playwright-core
$env:NODE_PATH = (Resolve-Path .local/node_modules).Path
node scripts/judge-smoke.cjs
```

The check interrupts a health request, retries, starts two guests, tests cross-owner access, saves and opens cases, reloads, edits by keyboard, checks module help, verifies mobile layout and logs out.

## Live checks

Start MongoDB, FastAPI and Vite. Run these in a separate PowerShell terminal.

```powershell
.\.venv\Scripts\python.exe -m scripts.check_mongo
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:8000/api/version
Invoke-RestMethod http://localhost:5173/api/health
curl.exe -i http://localhost:5173/api/projects
```

Expect 13 collections with unique business keys, matching connected health responses, API version 0.1.0, contract version 1 and HTTP 501 for the projects placeholder.

1. Open [Judge Demo](http://localhost:5173/) and use Refresh status. Expect FastAPI online and MongoDB connected.
2. Start a guest demo, save a partial case, switch cases and refresh the page. Verify the selected case and missing inputs. Review the empty states on each module tab. Check a second browser profile for isolation. Return to Dashboard for service checks.
3. Stop only your API process and refresh status. The dashboard should show FastAPI unavailable and MongoDB unknown. Restart the API and retry.
4. To test a database outage without stopping the MongoDB service, run the following in a separate temporary PowerShell window with an unused MongoDB port.

```powershell
$env:MONGODB_URI = 'mongodb://127.0.0.1:27999'
.\.venv\Scripts\python.exe -m uvicorn api.main:app --port 8001
```

From another terminal, run `curl.exe -i http://127.0.0.1:8001/api/health`. Expect 503 with degraded and disconnected. Version should still return 200. Stop the temporary process and close that window to discard its environment override.

## File and run acceptance

Use a dedicated development database with no outstanding jobs. Start Vite and the API, stop the continuous worker, then use the same Playwright setup as above.

```powershell
.\.venv\Scripts\python.exe -m scripts.check_config
.\.venv\Scripts\python.exe -m scripts.import_datasets
$env:NODE_PATH = (Resolve-Path .local/node_modules).Path
node scripts/run-smoke.cjs
.\.venv\Scripts\python.exe -m worker
```

The browser check submits two synthetic test files, swaps roles, verifies the receipt and checksum, double-clicks the run action, observes the waiting warning and launches a one-shot worker for each job. It checks terminal polling, filter and page controls, a changed file, earlier run isolation, an exact rerun and cancellation on navigation. Synthetic input records expire like other guest data. The last command starts continuous processing again.

`tests/test_runs.py` also covers size and format rejection, traversal, ownership, missing or incompatible packages, checksum validation, dataset version snapshots, worker timeouts, claim fencing, bounded lease recovery, expired input cleanup and non-finite metrics.

## Pending runtime checks

Once Docker is available, run the Compose steps in the README and repeat the browser checks. After installing MAFFT verify its version. Neither tool is needed for the current automated suite.
