# Team guide

| Member | Branch | Ownership | First integration check |
| --- | --- | --- | --- |
| 1 · UI | feature/frontend | web/ | Start Vite. Check service status via the shared Axios client and preserve planned labels on placeholders. |
| 2 · CORE | feature/backend | api/, worker/, shared/, reports/, scripts/ and integration | Run API tests and verify live indexes. Coordinate shared model changes, schema exports and API registration. |
| 3 · DNA | feature/genomics | engines/genomics/ and engines/audit/ | Match the genomics and safety examples and keep MAFFT optional at import time. |
| 4 · POP | feature/population | engines/population/ | Match the population example. Agree on input metadata and parameter units with CORE. |
| 5 · MAP | feature/habitat | engines/habitat/ | Match the habitat example. Document coordinate reference systems, units and missing data conventions. |

## Shared workflow

1. Use [Windows setup](../README.md) and read [the contracts](API_CONTRACTS.md). Run tests from the repository root.
2. The local repository begins on an unborn `main` branch. No remote, initial commit or publication is required for Phase 0. After the team establishes a baseline, use `develop` for integration and `main` for reviewed demo versions. Create your feature branch from `develop`, for example `git switch -c feature/frontend develop`.
3. Check `git status --short` and review diffs before editing or merging. Coordinate files outside your ownership with their owner. Keep any new tests in distinct, descriptive files. Avoid overwriting others' changes.
4. Keep all engine dependencies behind the agreed Python interface. No API requests, database access or credentials belong in engine functions. Return a clear blocked state for missing prerequisites. Keep real research files out of Git.
5. Include changed contracts, data needs, checks performed and blockers in your handoff. CORE coordinates integration and reruns the [verification checklist](TESTING.md).

Phase 2 adds a separate queue worker, private input pairs and frozen run snapshots. Continue using the existing web routes, cases API and [module contracts](API_CONTRACTS.md). Scientific engines and saved accounts remain pending.
