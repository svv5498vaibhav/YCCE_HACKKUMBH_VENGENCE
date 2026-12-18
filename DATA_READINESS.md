# Data readiness

## Evaluation inputs

The evaluation creates a fresh pair of 750-base synthetic test records with one controlled difference at position 221. The generated report records the seed, provenance and SHA-256 digests. This pair is isolated from the public data. The plant benchmark reuploads the public subset described below. It uses the first 12 eligible samples and next two donors for illustrative inheritance simulations. Neither offspring nor future generations are observed records.

The evaluator expects .tools/arabidopsis-panel.vcf, .tools/alps-bio_1.tif, .tools/alps-bio_12.tif and .tools/alps-elev.tif with digests pinned in scripts/benchmark.py. The latter three are user-imported public WorldClim crops. Their generic upload origin is unverified and source URLs are retained. GBIF is queried anew in online mode. Repeated queries can yield different records. Missing or changed local fixtures block the affected measurements. The local project files and evaluation outputs remain outside version control except for [the generated evaluation summary](EVAL_REPORT.md).

## Alpine ibex habitat

The separate local project **Alpine ibex habitat** contains a [GBIF Capra ibex](https://www.gbif.org/species/2441055) snapshot retrieved 18 December 2026 UTC. Three pages yielded 300 presence records with 39 valid, 93 warnings and 168 requiring review. The original JSON retains licences, dataset identifiers, dates, issues and coordinate uncertainty as supplied. This convenience sample can change on retrieval. It has no survey design or archived download DOI.

The native [WorldClim 2.1](https://www.worldclim.org/data/worldclim21.html) 10 arc-minute BIO1, BIO12 and elevation grids were cropped to 4–17°E and 43–49°N without resampling. The local originals are in .tools and the uploaded crops have independent stored checksums. Of 2,808 grid cells, 2,536 had complete coverage. No land-cover layer was included.

MaxEnt trained on 50 occupied cells. At the hypothetical 0.5 threshold only 4 of 13 eastern holdout cells were captured. Current suitable area was 77,432.1 km² and the controlled +2.5°C scenario yielded 90,266.1 km². Weak holdout capture, coarse resolution, sampling bias and a historical climate baseline limit interpretation. These estimates cannot establish a benefit from warming or guide release decisions. The example includes no actual future layers or demographic assumptions.

Fresh installations start empty. The first local project contains the [NCBI Arabidopsis thaliana chloroplast reference](https://www.ncbi.nlm.nih.gov/nuccore/NC_000932.1) retrieved on 18 December 2026 UTC. No datasets ship in Git. Offline fixtures in backend/test_datasets.py and backend/test_comparisons.py are labelled synthetic test data. They represent no biological observations.

The local FASTA contained 156,749 bytes and one sequence of 154,478 bases, with zero ambiguous symbols. SHA-256 was `9439e8fd98eb7a98892e6bf3d13ceedc15d2b233b57176f01ca4274f6b692dc5`. This supports sequence inspection only. No individual genotypes, validated population sample, occurrence survey or climate layer has been established for this project.

## Comparative example

The separate Plant chloroplast comparison project contains two partial rbcL records retrieved through NCBI E-utilities, [Arabidopsis thaliana KM360643.1](https://www.ncbi.nlm.nih.gov/nuccore/KM360643.1) and [Brassica rapa KM360676.1](https://www.ncbi.nlm.nih.gov/nuccore/KM360676.1). The forward MAFFT run has 1,395 columns, 1,355 exact matches, 35 SNP candidates and one uncertain five-column leading gap. Different partial record boundaries can explain a terminal gap. No annotation or orthology claim was made.

## Storage

The CRISPR provenance page recomputes the file digest on each request. Prior QC is historical. A matching digest confirms file integrity only. The app does not certify any dataset as a complete reference genome. The page does not interpret missing off-target results as zero hits.

Add a dataset from a project and record its source. Multipart uploads can use temporary disk space before the backend writes the final file in 1 MiB chunks. Allow space for both copies. Structural checks read saved files without changing them. The database stores metadata, latest QC report, archive state and relative keys. The default file location is data/files/ and the database is data/geneark.sqlite3. Both are ignored by Git.

Before importing research data, confirm access rights and record the source release, license, collection context and relevant reference assembly or raster coordinate system. Keep sensitive locations and restricted records out of this development environment.

## Population panels

The Arabidopsis population panel project uses [vcf2gwas example data](https://github.com/frankvogt/vcf2gwas/blob/7ec51cefb9ca34ea8b5071a29452c5b5f750eb49/vcf2gwas/input/example.vcf.gz) from the [1001 Genomes example described in the manual](https://github.com/frankvogt/vcf2gwas/blob/main/MANUAL.md). The upstream compressed file SHA-256 was `7b924d7c45e5527e5efe610344a5ebbd5bb9b61f2b984d32dc0058ea58b3295a`. Its header records Beagle processing. The file does not identify the assembly or establish which individual calls were imputed upstream.

The local subset retains the original header and all 58 samples. For each chromosome independently, starting at row index zero, keep every ceil(record count / 64)th record in original order. This yielded 64 markers on each of five chromosomes. The uncompressed panel SHA-256 is `e1f8761bc9e2ffa70591dbfee662826899a91271a3b01b26e67de06b95f906fe`. PLINK used 201 polymorphic markers for heterozygosity and reported missingness for all 320. This subset is a software demonstration, not a representative survey.

**Synthetic genotype data — not observed biological data.** A separate demo project contains a generated VCF with 24 individuals, 96 independent markers and seed 42. The saved rescue example uses the first 12 simulated samples as founders and the next as a recurring donor. Do not merge these projects for analysis.

## Tool inventory

Run the following from the root to print status, detected version where available, and the official distribution or source for each entry.

```powershell
.\.venv\Scripts\python.exe scripts\check_tools.py
```

The verified environment includes PLINK 2.0.0-b.1.6, MAFFT 7.526, Java 26.0.1, MaxEnt 3.4.4, Biopython 1.89, Rasterio 1.5.2, Pyogrio 0.13.0 and Shapely 2.2.0. Rasterio and Pyogrio provide working GDAL-backed readers. Standalone GDAL CLI and osgeo bindings were absent. BLAST+, VEP, SnpEff, Cas-OFFinder, the Azimuth model, SLiM, msprime and tskit remain unavailable.

The check covers Python distribution metadata in the selected interpreter, commands on PATH, optional file settings in .env and conventional tools/maxent.jar and tools/snpEff.jar locations. It checks for bundled Azimuth pickle files without loading them. File presence and version metadata do not prove compatibility. No scientific tools are installed by the script.
