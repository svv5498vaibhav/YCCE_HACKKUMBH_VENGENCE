# Architecture

## Running system

```text
Browser → React Router → Axios /api → Vite proxy → FastAPI → PyMongo → MongoDB
                                                        ↳ OpenAPI /docs
```

- React 19 and TypeScript run on Vite. Tailwind CSS and a local shadcn/ui Button provide the shared UI foundation. Lucide supplies icons. Recharts, Leaflet and React Leaflet are installed for future work.
- Vite reads the root environment and proxies `/api` to `BACKEND_URL`. Only `VITE_` variables are exposed to browser code. Keep all keys and session settings server-side. A production host serving `web/dist` must provide SPA history fallback and proxy `/api`, or set a public API base URL at build time.
- FastAPI loads Pydantic settings, allows the configured frontend origin and opens one thread-safe PyMongo client per application lifespan. Synchronous database calls run off the event loop. Startup and health check the database and retry index setup on recovery. The version endpoint stays available during an outage.
- The settings resolve relative data and storage paths against the repository root. MongoDB holds references and metadata. See [storage rules](DATA_REQUIREMENTS.md).

## Worker boundary

`worker.runner.run_task(context, storage_dir)` dispatches one validated context to the corresponding module. It creates a per-run output directory, checks result identity and measures elapsed time. Each module exposes `analyze(context, output_dir)`. Modules import the shared contract and have no dependency on FastAPI or PyMongo.

The API freezes each submitted snapshot in MongoDB. A separate worker atomically claims a run, executes one module per child process and saves each response under a lease. The four stubs remain blocked. See [queue recovery](PHASE_2.md) and [contracts](API_CONTRACTS.md).

## Deployment boundary

Local development uses three processes plus MongoDB. Compose defines four services with MongoDB internal to its network, ports bound to loopback, input data mounted read-only, writable storage and a database volume. Keep Judge Demo local.

The browser keeps the selected case ID and pending idempotency request data in session storage. A server-verified opaque cookie uses HttpOnly, SameSite Strict and path `/api`. HTTPS frontend configuration enables Secure. The CSRF token is held in memory and restored from the session endpoint on refresh. Expiry is absolute. Logout revokes access immediately. See [API contracts](API_CONTRACTS.md) for the headers and write rules.
