# Working with datasets

Create or open a project, select **Add dataset**, and choose Upload or Public sources. The cross-project Datasets & QC screen also lets you select a destination project. Upload requires a filename and source. Provide species, assembly, accession, DOI and licence when known. Select DNA, RNA or protein for FASTA when the molecule is known.

A saved file receives a quality report and a job ID. A completed job indicates that the checks ran. The file can still be invalid. Review warnings before use. Invalid files remain available for inspection and download with downstream use blocked. Correct the source file and upload it as a new dataset. Validate checks the original digest again and replaces the latest report. Archive hides a record from active lists while preserving its bytes and metadata. Archived files remain downloadable and can be restored.

## File checks and limits

| Input | Scope |
| --- | --- |
| FA, FASTA, FNA | Biopython SeqIO checks IDs, duplicates, empty sequences, lengths, declared alphabet, invalid and ambiguous symbols. Automatic mode assumes DNA or RNA and raises a warning. |
| FQ, FASTQ | Biopython reads uncompressed DNA reads, checks sequence and quality lengths, printable qualities and alphabets. |
| VCF, VCF.GZ, BCF | Text VCF 4.0–4.5 subset. Checks headers, field counts, positions, common allele representations, quality, names, FORMAT order, GT delimiters and allele indexes. Reports complete and incomplete sample calls. Compressed diploid BCF2 requires PLINK 2. See [population limits](POPULATION.md). |
| GFF3, GTF, BED | Tab-separated fields and coordinates. GFF3 and GTF use positive inclusive intervals. BED uses zero-based nonempty half-open intervals. |
| CSV, TSV | UTF-8 with a header, at least two unique nonempty column names, data rows and consistent column count. |
| JSON, GeoJSON | Nonempty JSON objects or arrays. GeoJSON requires valid nonempty geometry with longitude and latitude bounds. |
| GeoPackage, Shapefile | Pyogrio checks the first vector layer, feature count, geometry type and CRS metadata. ZIP one Shapefile with matching SHP, SHX, DBF and preferably PRJ. No extraction to disk. |
| TIF, TIFF | Rasterio checks GeoTIFF metadata and a sample pixel. Confirm CRS, extent, units, nodata and alignment before combining layers. |

File checks are synchronous. Use trusted files. Leave memory for the largest FASTA record, the set of sequence IDs and complete JSON documents. Raster and vector checks do not examine every cell or geometry. Compressed inputs include VCF.GZ and BGZF-compressed BCF. Unsupported extensions, incompatible BCF and unrelated ZIPs are rejected. The API keeps storage keys internal.

## Public sources

Public queries go to the selected provider. Never send confidential study labels or sensitive locality details. Browser searches show five records per page. Import page as JSON fetches that page again and saves the returned records as a JSON array. Records may change between preview and import. The API stores the query, provider, retrieval time, identifiers and available rights metadata. Unspecified rights require separate review.

- [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25499/) searches nucleotide and assembly metadata. Search nucleotides for NC_000932.1, then select Import FASTA. Assembly records link to NCBI Datasets for full downloads. Unpack assemblies locally and upload the selected supported files.
- [Ensembl REST](https://rest.ensembl.org/documentation/) supports species search, stable ID lookup and sequence metadata. Sequence records also offer FASTA import.
- [ENA Portal](https://www.ebi.ac.uk/ena/portal/api/) accepts a run accession or numeric taxon ID. The app imports sequencing metadata only. Paging uses a bounded prefix of the first 500 hits.
- [GBIF occurrences](https://techdocs.gbif.org/en/openapi/v1/occurrence) accepts scientific names or individual numeric keys. Record-level licences remain in the JSON. For a formally citable download, use GBIF's download service and record its assigned DOI.
- [WorldClim 2.1](https://www.worldclim.org/data/worldclim21.html) provides manual selections. Choose a variable and resolution on the official page. Download and extract the archive, then upload one GeoTIFF at a time. Record the URL, version, period, resolution, variable and units in Source and provide the stated licence and DOI where available. No WorldClim API is assumed.

Remote requests use fixed HTTPS endpoints, a 6-second connection timeout, a 20-second read timeout and at most three attempts with backoff for transient failures. Responses are limited to 32 MiB each. For larger inputs, download directly from the official source and upload locally.

## API reference

See [interactive API documentation](http://127.0.0.1:8000/docs). Paths below are relative to the API origin.

| Method | Route | Purpose |
| --- | --- | --- |
| POST | /api/projects/{project_id}/datasets | Multipart file, source and optional provenance |
| GET | /api/datasets | Active list. Filter with project_id or select archived=true |
| GET | /api/datasets/{id} | Metadata and attributes.qc |
| GET | /api/datasets/{id}/download | Original attachment |
| POST | /api/datasets/{id}/validate | Verify checksum and rerun checks |
| POST | /api/datasets/{id}/archive | Archive or pass restore=true to restore |
| GET | /api/sources/{provider} | Search using q, kind, limit and offset |
| POST | /api/projects/{project_id}/acquire | JSON body with provider, kind, q and optional pagination |

Provider names are ncbi, ensembl, ena and gbif. Supported kinds respectively are nuccore or assembly, species or gene or sequence, read_run, and occurrence or record. To download a single FASTA through acquire, specify kind fasta with an NCBI nucleotide accession or Ensembl stable ID.
