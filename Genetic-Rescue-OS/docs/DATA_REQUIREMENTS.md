# Data requirements

No scientific inputs are needed to initialize this repository. The queued examples under `fixtures/` illustrate data structures and contain no research measurements.

| Location | Planned contents | Metadata to agree before ingestion |
| --- | --- | --- |
| data/genomics/ | Authorized FASTA datasets | Source, taxon, accession or dataset release, sequence type and provenance |
| data/population/ | Population observations | Population identifier, observation period, units and missing-value policy |
| data/habitat/ | Climate and habitat layers | Source, release, date range, CRS, resolution, units, extent and nodata value |
| data/references/ | Supporting references | Publisher, release, retrieval date, license and attribution |

## Storage layout

- `storage/uploads/` holds original files.
- `storage/results/<runId>/<module>/` holds per-module outputs.
- `storage/reports/` holds generated PDF and Markdown files. Root `reports/` is reserved for source code.

Keep file contents outside MongoDB. Each FileReference carries a stable `artifactId`, forward-slash path relative to the storage root, lowercase 64-character SHA-256 digest, byte count, media type and JSON metadata. The artifact document also records project ownership and optional run lineage. Compute checksums from the original bytes and retain source and license information. Before future file operations, resolve paths and enforce containment within the intended directory.

Git ignores local input and output files. Keep credentials and sensitive species locations out of fixtures, screenshots, logs and reports. No datasets are bundled or downloaded. See [file registration and dataset manifests](PHASE_2.md) for metadata, limits, integrity checks and compatibility rules.
