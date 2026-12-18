# Pairwise comparative genomics

Choose **Comparative Genomics**, select a project, and provide a reference and a query. Each input can be one raw pasted sequence, one pasted FASTA record or an active single-record FASTA that passed structural QC with or without warnings. Select a region with one-based inclusive bounds. For larger stored records, enter an end position to keep the selected region within 10,000 residues. This is a forward-only alignment of two selected sequences. Whole genomes, strand discovery and multi-record files are outside scope.

Select DNA, RNA or protein for pasted input. The inputs must have the same type. The dataset's QC report supplies its molecule type. Review any automatic assignment before comparison. The app saves pasted records as new FASTA datasets when a run starts. A raw paste gets a generated header. Invalid requests and missing MAFFT do not register pasted inputs. Both inputs and tool parameters are preserved even if a launched job fails.

## Install MAFFT

On Windows, use the [official all-in-one package](https://mafft.cbrc.jp/alignment/software/windows_without_cygwin.html). From the repository root, on a fresh installation run the following in PowerShell.

```powershell
New-Item -ItemType Directory -Force tools | Out-Null
Invoke-WebRequest -Uri https://mafft.cbrc.jp/alignment/software/mafft-7.526-win64-signed.zip -OutFile tools\mafft-7.526.zip
Expand-Archive -LiteralPath tools\mafft-7.526.zip -DestinationPath tools
.\tools\mafft-win\mafft.bat --version
```

Alternatively set MAFFT_BIN in .env to the full path of an installed MAFFT launcher. On Debian or Ubuntu run `sudo apt update && sudo apt install mafft`. Restart the API and check [tool availability](http://127.0.0.1:8000/api/comparisons/tools). An explicit MAFFT_BIN override takes priority over local installation and PATH. A missing or unresponsive launcher blocks the run. There is no substitute aligner.

## Reproducibility and interpretation

Each job runs MAFFT in a separate temporary directory, using fixed input labels and file names. It requests input order, one thread and explicit nucleotide or protein mode. The subprocess timeout is 90 seconds. The command receives no user filenames or command flags. The report includes the installed version, parameters, Biopython version, SHA-256 digests, original record IDs, dataset IDs, selected boundaries, exit code and the last 4,000 characters of stderr. RNA is normalized to DNA letters during alignment and restored for display. Biopython parses both rows. The workflow rejects a changed record order or a difference between either ungapped row and its input.

The saved FASTA uses uppercase letters and stable reference/query labels. The JSON report contains the alignment digest, rows, summary, warnings, optional evidence and differences. Downloads verify the corresponding artifact digest. The database stores file keys and hashes linked to the run.

| Metric | Interpretation |
| --- | --- |
| Aligned length | Number of columns including gaps |
| Conserved | Exact matches of canonical residues |
| Variable | Columns with different characters, including gaps |
| Ambiguous | Columns containing any noncanonical residue. Equal ambiguous characters count as neither conserved nor variable. |
| Identity | Conserved columns divided by all columns |
| Similarity | For proteins, canonical pairs with a positive BLOSUM62 score divided by all columns. For nucleotides, exact canonical identity. |
| Gaps | Columns containing a gap and counts by input |

Coordinates in the difference table are one-based inclusive alignment columns. A reference record position counts non-gap residues from the beginning of the supplied record after adding the selected region offset. For deletions the position is the first deleted residue. Insertions have no reference residue. Adjacent gaps on the same side form a single event. Alignment boundaries can change gap placement. Terminal gaps and ambiguous symbols are marked uncertain. A nucleotide substitution is a candidate difference, not a population genotype.

The optional evidence grouping displays events with matched predictions first, followed by unannotated observations and then uncertain events. Within each group the original column order is retained. No pathogenicity score, conservation fitness benefit, causal inference or intervention recommendation is derived.

## Optional evidence

**BLAST+** uses [NCBI BLAST+](https://www.ncbi.nlm.nih.gov/books/NBK279690/) blastn or blastp on PATH or the BLASTN_BIN and BLASTP_BIN overrides. It searches the supplied query against the supplied reference as the sole subject and requests one local alignment. The report keeps percent identity, query coverage for that alignment, E-value, bit score, coordinates and aligned strings. E-values reflect this small search space. A hit is a possible homolog. No reciprocal search, database-wide ranking or orthology confirmation is performed.

**SnpEff** is the supported optional annotation backend. Use an existing trusted [SnpEff installation](https://pcingola.github.io/SnpEff/) with a local database. Set SNPEFF_JAR for Java or SNPEFF_BIN for an executable. Set SNPEFF_DB to the exact database identifier, SNPEFF_DATA to the directory containing that database and SNPEFF_REFERENCE to a matching, complete single-contig FASTA. Restart the API. The reference dataset's Assembly field must equal SNPEFF_DB. The operator must establish the database and contig release match. File existence and a version response are preflight checks. Execution and matching output are required for predictions.

Opt in at launch. Only unambiguous DNA substitutions from a region with a unique exact forward match in that contig are eligible. The app verifies returned chromosome, position, reference and alternate allele before accepting ANN terms, assigned impact and raw evidence. It skips entries with errors or warnings. Insertions, deletions, proteins and unmapped events remain unannotated. The report preserves the database and reference checksums when annotation is attempted. A blocked or failed annotation leaves the observed differences available.

## API and Part 4 handoff

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/comparisons/tools | Tool versions, installation guidance and annotation prerequisites |
| POST | /api/comparisons | Synchronous run with project_id, reference, query and optional annotate |
| GET | /api/comparisons?project_id=… | Project history, newest first |
| GET | /api/comparisons/{id} | Persisted status and completed report |
| GET | /api/comparisons/{id}/download/alignment | Aligned FASTA |
| GET | /api/comparisons/{id}/download/report | JSON report |

Each input accepts either dataset_id with optional start and end, or fasta with molecule. Inspect the returned status field, including for a failed launched run. HTTP 422 identifies invalid input. HTTP 503 with installation guidance indicates unavailable MAFFT.

Part 4 consumers should retain run ID, dataset IDs, file digests and region offsets. Use only completed reports and recheck source eligibility. Treat the difference list as observations in an alignment. Only separate verified_contig and verified_position fields can identify verified positions within the configured contig. The reference_record_position field is local to the original FASTA. A missing consequence represents absent evidence. No action should be inferred from report order.
