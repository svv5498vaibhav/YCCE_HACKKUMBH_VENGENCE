# Development status

Verified on 19 December 2026.

| Area | State |
| --- | --- |
| React, TypeScript, Vite, Tailwind | Development server and production build verified. Responsive dashboard, routing, search, grid and list views. |
| FastAPI and Pydantic | Live and ready endpoints, local CORS, typed client, create/list/detail and file registration verified. |
| SQLite and Alembic | Automatic local startup at revision 0001. Schema matches the SQLAlchemy models. |
| Datasets & QC | File registration and checksum display work. Scientific QC is pending. |
| Jobs, analyses, results | Metadata persistence tested. No execution or scheduling. |
| Comparative Genomics, CRISPR, Population Genetics, Breeding & Rescue, Ecology & Climate, Reports | Navigation and scope notices only. |
| PostgreSQL | Version 18 service accepting connections. Project credentials unavailable. Integration unverified. |
| Docker, Redis and Celery | Undetected in the inspected runtime. No local dependency on these services. |

The app is for single-user development. There is no authentication, deletion workflow, resumable upload, or automated cleanup after a process crash. Lists currently fetch all metadata. Add pagination before scaling up. See [data readiness](DATA_READINESS.md) for scientific dependencies.
