# Data readiness

The workspace starts empty. No reference genomes, variants, ecological rasters, species records, licensed model weights or validated benchmark datasets are bundled. Browser and backend checks used synthetic byte fixtures.

## Storage

Add a dataset from a project and record its source. Multipart uploads can use temporary disk space before the backend writes the final file in 1 MiB chunks. Allow space for both copies. FASTA, VCF, raster and other files are treated as opaque bytes. The database stores metadata and relative keys. The default file location is data/files/ and the database is data/geneark.sqlite3. Both are ignored by Git.

Before importing research data, confirm access rights and record the source release, license, collection context and relevant reference assembly or raster coordinate system. Keep sensitive locations and restricted records out of this development environment.

## Tool inventory

Run the following from the root to print status, detected version where available, and the official distribution or source for each entry.

```powershell
.\.venv\Scripts\python.exe scripts\check_tools.py
```

The 19 December 2026 check detected Java 26.0.1. Missing entries were Biopython, MAFFT, BLAST+ (blastn), VEP, SnpEff, Cas-OFFinder, the Azimuth model, PLINK 2, SLiM, msprime, tskit, MaxEnt JAR, GDAL CLI and Python bindings, and Rasterio.

The check covers Python distribution metadata in the selected interpreter, commands on PATH, optional file settings in .env and conventional tools/maxent.jar and tools/snpEff.jar locations. It checks for bundled Azimuth pickle files without loading them. File presence and version metadata do not prove compatibility. No scientific tools are installed by the script.
