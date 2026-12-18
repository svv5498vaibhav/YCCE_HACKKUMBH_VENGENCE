# GeneArk evaluation

Generated 2026-12-18T20:29:29.371458+00:00 · data/evaluations/20261218T202827641375Z

Windows-11-10.0.26300-SP0 · AMD64 Family 25 Model 116 Stepping 1, AuthenticAMD · 16 logical CPUs · Python 3.14.3 · Node v24.16.0

## Verification

- Backend suite · 54 passed, 0 failed or errored, 0 skipped · process PASS
- TypeScript and Vite production build · PASS
- Headless demo smoke test · PASS {"browser":"159.0.4402.55","projects":5,"charts":4,"maps":1,"demos":1,"routes":["datasets","ecology","population","breeding","genomics","crispr"]}
- SQLite · Alembic revision 0001, no pending schema operations, foreign keys and integrity checked. Results read back after restart.
- Module classifications distinguish the local implementation from unverified external tools. A fixture pass tests code behavior only.

## Module audit

Module | Classification | Scope
--- | --- | ---
Projects, SQLite and file storage | IMPLEMENTED AND TESTED | Local single-user runtime
Datasets, QC, archive and downloads | IMPLEMENTED AND TESTED | Structural checks and provenance
NCBI, ENA, Ensembl and GBIF lookup | IMPLEMENTED AND TESTED | Network-dependent
MAFFT and variant candidates | IMPLEMENTED AND TESTED | Selected forward regions only
BLAST+ similarity | BLOCKED | No live search in this benchmark
Orthology | NOT IMPLEMENTED | No confirmed ortholog calls
SnpEff annotation | BLOCKED | Requires compatible database and verified mapping
VEP | NOT IMPLEMENTED | No VEP adapter
CRISPR provenance | IMPLEMENTED AND TESTED | Read-only digest and prior comparisons
SpCas9 NGG discovery | NOT IMPLEMENTED | No guide outputs
Doench 2016 / Azimuth and Cas-OFFinder | BLOCKED | No operational analysis endpoints or substitute models
PLINK 2 genotype QC | IMPLEMENTED AND TESTED | Individual diploid calls
Mendelian offspring | IMPLEMENTED AND TESTED | Seeded transmissions
12-founder rescue | IMPLEMENTED AND TESTED | Custom independent-locus simulator
SLiM, msprime and tskit | NOT IMPLEMENTED | Inventory only
GBIF presence and WorldClim import | IMPLEMENTED AND TESTED | Manual raster import and paged presence lookup
MaxEnt and +2.5°C | IMPLEMENTED AND TESTED | Same fitted model for stress projection
Range baseline and future layers | IMPLEMENTED AND TESTED | Fixture coverage only for future replacement layers
Conditional persistence | IMPLEMENTED AND TESTED | Synthetic test assumptions only
Project reports | IMPLEMENTED AND TESTED | Saved jobs and artifact integrity
Dashboard, charts and maps | IMPLEMENTED AND TESTED | See browser check
Workspace access | PARTIAL | Optional shared key and origin checks. No user accounts or ownership roles
Jobs | PARTIAL | Inline execution with database status. No background queue or crash recovery
PostgreSQL | IMPLEMENTED NOT TESTED | SQLite used for this evaluation
Redis and Celery | NOT IMPLEMENTED | No workers configured

## Detected tools and run versions

Component | Evidence
--- | ---
biopython | 1.89
rasterio | 1.5.2
geopandas | 1.2.1
shapely | 2.2.0
numpy | 2.5.5
pandas | 3.1.2
pyproj | 3.8.0
fastapi | 0.168.3
sqlalchemy | 2.0.59
alembic | 1.20.1
msprime | missing
tskit | missing
MAFFT | 7.526
BLASTN | missing
BLASTP | missing
VEP | missing
SnpEff | SnpEff executable or Java/JAR unavailable.
PLINK 2 | PLINK v2.0.0-b.1.6 64-bit (8 Dec 2026)
GeneArk independent-locus Mendelian simulator | 1.0
SLiM | missing
Java | java version "26.0.1" 2026-04-21
MaxEnt JAR SHA-256 | 4c856e55412f70c5597b03cf9aaaf27e0782e0921f937262273b68bdcb8fee5e
MaxEnt | 3.4.4

## Measured requests

Operation | Status | Input or reason | Elapsed ms
--- | --- | --- | ---
Upload + QC | PASS | demo-ref.fa · 764 bytes | 48.31
Upload + QC | PASS | demo-alt.fa · 764 bytes | 17.73
MAFFT | PASS | 2 × 750 nt synthetic | 1545.92
Azimuth scoring | BLOCKED | Provenance only. No operational scoring integration. | —
Cas-OFFinder scan | BLOCKED | Provenance only. No operational scan integration. | —
Upload + QC | PASS | arabidopsis-panel.vcf · 84843 bytes | 43.54
PLINK 2 | PASS | 84843 bytes · public VCF | 130.03
Mendelian draw | PASS | 2 parents | 23.86
12-founder simulation | PASS | 50 generations × 5 paired replicates · 48 individuals · 2 donors | 124.04
GBIF | PASS | up to 300 records · live network | 9114.46
Upload + QC | PASS | alps-bio_1.tif · 11642 bytes | 27.71
Upload + QC | PASS | alps-bio_12.tif · 11642 bytes | 19.57
Upload + QC | PASS | alps-elev.tif · 6001 bytes | 11.95
Habitat + stress | PASS | 3 × 78 × 36 cells · +2.5°C · MaxEnt | 1914.57
Project Markdown | PASS | 2 inputs, 1 jobs | 6.04
Project Markdown | PASS | 1 inputs, 3 jobs | 14.93
Project Markdown | PASS | 4 inputs, 1 jobs | 7.72

Each timing is one wall-clock observation through FastAPI TestClient including database and file operations. Upload includes structural QC. GBIF includes network time. Markdown includes result integrity checks. These are local measurements without load testing.

## Persisted evidence

New FASTA seed 3282491186. Separate projects keep unrelated organisms and synthetic inputs apart. Per-record licences remain in the saved GBIF snapshot.

### DEMO / SYNTHETIC DATA · newly generated alignment

d8c77974-ae4a-4c4d-9231-940048fcbf39

- demo-ref.fa · 764 bytes · synthetic · QC warning · DEMO / SYNTHETIC DATA · random seed 3282491186 · SHA-256 `b4dcb5456139497637ea08f09d7366d60b1c77ce697ab43db7e16e1c10261a70`
- demo-alt.fa · 764 bytes · synthetic · QC warning · DEMO / SYNTHETIC DATA · random seed 3282491186 · SHA-256 `e24856aa8ae6096e2caf90ffbb20cbc75cc7ef25c20b943ce690f4aa2152e525`

**pairwise_mafft** · completed · MAFFT 7.526 · run `ce8c00b3-179b-4288-9972-e371193c1b5b`

**DEMO / SYNTHETIC DATA**

aligned_length = 750, conserved_columns = 749, variable_columns = 1, ambiguous_columns = 0, gap_columns = 0, reference_gaps = 0, query_gaps = 0, identity_percent = 99.8667, similarity_percent = 99.8667, difference_count = 1

Selected forward regions only. Differences do not establish harm or orthology.

Report SHA-256 `b597458e33aa8177d0e68cbf0b6b772d3520eedf647ea448cf817c472038b122`
- Assumed DNA alphabet. Confirm the molecule type before use.

### Public plant panel

a65e9b3c-6392-40be-bdbd-305c1652e0b5

- arabidopsis-panel.vcf · 84843 bytes · observed · QC valid · https://raw.githubusercontent.com/frankvogt/vcf2gwas/7ec51cefb9ca34ea8b5071a29452c5b5f750eb49/vcf2gwas/input/example.vcf.gz · 64 records per chromosome, upstream Beagle processing · SHA-256 `e1f8761bc9e2ffa70591dbfee662826899a91271a3b01b26e67de06b95f906fe`

**rescue** · completed · GeneArk independent-locus Mendelian simulator 1.0 · run `bd8e3b70-a5cb-4b40-9b3e-239949e03ed5`

random final heterozygosity = 0.045279947916666674, managed final heterozygosity = 0.015234375000000003

Independent loci, paired simulations. No survival prediction.

Report SHA-256 `a171f995740bf239eb383b3d34dc9dd1d3023aa72e5600bf80b38551818d9a2b`

**offspring** · completed · GeneArk independent-locus Mendelian simulator 1.0 · run `b8b560a9-c6cd-4a8f-bc58-36e2c77205ab`

called = 320, heterozygous = 41, homozygous = 279, missing = 0, observed_heterozygosity = 0.128125

Seeded inheritance draws do not measure fitness.

Report SHA-256 `12b12552fd9928bd9f2454c8b4e6f587e990c2e423a4c9f67e78a27fee5770cb`

**plink_qc** · completed · PLINK 2 PLINK v2.0.0-b.1.6 64-bit (8 Dec 2026) · run `f6329729-8ce6-4d9a-8f99-978d8041aea0`

samples = 58, variants = 320, polymorphic = 201

Diploid biallelic panel. Check assembly, missing calls and sample bias.

Report SHA-256 `b61cc1762e5dda03267c4e462baf508cb688030becbdcb10a590101da92bbebf`
- Reference assembly unknown. Within-panel comparisons only.
- Assumes diploid autosomes. Assembly and REF bases have not been independently verified.
- F uses within-panel frequencies with small-sample correction. Linked loci, relatedness and structure affect this estimate.
- Exploratory PCA only. MAF ≥ 0.05, missingness ≤ 10%. No LD pruning or relatedness correction.

### Alpine habitat

b6780f1a-c87b-47d8-a91c-41eeeefc29cc

- gbif-2441055.json · 2153607 bytes · observed · QC valid · https://api.gbif.org/v1/occurrence/search · SHA-256 `b343c8f1f45b80564399d6528f456bfbad988f00bc4eb9c2ac2979de3192040e`
  - Retrieved 2026-12-18T20:29:27.051513+00:00 · 2441055 · See per-record license
- alps-bio_1.tif · 11642 bytes · unverified · QC valid · https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_bio.zip · native crop 4–17°E, 43–49°N · SHA-256 `5d28a5d5cc3902b0dacff783c75ed780f495bafdfeababb57cbb4c478b25cfec`
- alps-bio_12.tif · 11642 bytes · unverified · QC valid · https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_bio.zip · native crop 4–17°E, 43–49°N · SHA-256 `d038c12188698c7abe4c5104d92b5742792a641d5786e16bc5c5d8e68ebcabd1`
- alps-elev.tif · 6001 bytes · unverified · QC valid · https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_elev.zip · native crop 4–17°E, 43–49°N · SHA-256 `a25a21fca806be6b22d44a6af999bdfc63c6e509f9a368f6fb2eaed7e7d0ad0c`

**habitat** · completed · MaxEnt 3.4.4 · run `a9561e2d-4cdb-4026-b561-f79956258bfb`

current km² = 77432.05, stress km² = 90266.08, records = 300, occupied cells = 63, training cells = 50, missing cells = 272, threshold = 0.5, holdout capture = 4/13

Presence sampling can be biased. Controlled warming is not a climate forecast.

Report SHA-256 `12528019405e919cc886b19b534de94bb652f713989a3294ae1aa4a15230fe2f`
- GBIF sampling and detection bias may distort results. Missing uncertainty and rounded points are allowed.
- Controlled +2.5°C temperature stress test only. Other predictors held fixed. Suitability does not establish occupancy or survival.
- Missing unit tags rely on uploader declarations. Check climate period and spatial precision.
- Excluded predictors: landcover
- Cloglog model output. Range rules unused. Check extrapolation, clamping and background extent.

## Interpretation

The public Arabidopsis example is a fixed-stride subset with upstream Beagle processing and undeclared assembly. Founder and donor selections are illustrative. Simulations do not establish fitness, persistence or rescue benefit.

The Alpine example uses 1970–2000 climate normals, an opportunistic GBIF sample and a hypothetical 0.5 threshold. Review eastern holdout capture before interpreting area changes. No future climate forecast, experimental validation or demographic inference is claimed.

This is a local MVP. See README.md for rerun commands and DATA_READINESS.md for source preparation.
