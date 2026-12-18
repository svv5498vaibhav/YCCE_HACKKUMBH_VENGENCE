# Phase 0 handoff · 18 December 2026

The repository was initialized locally on `main` using the supplied Phase 0 brief. No remote, commit or push was created. Windows Git required a user-level `safe.directory` entry for this repository path because the setup sandbox owns the new directories.

## Verified locally

| Check | Outcome |
| --- | --- |
| Runtime | Windows, Python 3.14.3 in .venv, Node.js 24.16.0, npm 11.13.0 |
| Dependency checks | pip check passed. Scientific, geographic and reporting libraries imported successfully. |
| Backend and contracts | 28 pytest checks passed, including the directory layout and generated JSON Schemas |
| MongoDB | Live ping succeeded. All 13 collections and their unique business indexes verified. |
| Outage handling | A separate client using an unreachable local port received HTTP 503 and disconnected. Version still returned 200. |
| API and proxy | Live health and version worked. The projects placeholder returned HTTP 501 through Vite. |
| Browser | Headless Chrome visited all 11 routes, checked refresh and offline service labels, and verified navigation at 375 px. |
| Frontend | TypeScript and Vite production build passed. |
| Compose | YAML parsed. Container build and startup pending Docker availability. |

## Handoff limits

Docker and MAFFT are unavailable locally. Installation and future checks are in the [README](../README.md). The [testing guide](../docs/TESTING.md) includes local verification commands.

The worker only dispatches individual calls. No analysis runs, uploaded sequences, habitat layers, metrics or reports were generated. Domain APIs return 501 and module stubs return blocked. All remaining development awaits the next prompt.
