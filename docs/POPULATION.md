# Population genetics and breeding

## Setup

Install the locked dependencies as in the [quick start](../README.md). The application checks PLINK 2 with its version command. It uses PLINK2_BIN when set, then the project-local Windows executable, then PATH. PLINK 1 is unsupported. This workspace has the Windows 64-bit build of PLINK 2.0.0-b.1.6. The tools directory is ignored by Git.

For a fresh Windows installation, use the [official PLINK 2 downloads](https://www.cog-genomics.org/plink/2.0/). To reproduce the verified build in PowerShell, run the following from the repository root.

```powershell
New-Item -ItemType Directory -Force tools | Out-Null
Invoke-WebRequest -Uri https://github.com/chrchang/plink-ng/releases/download/v2.0.0-b.1.6/plink2_win64.zip -OutFile tools/plink2_win64.zip
Get-FileHash tools/plink2_win64.zip -Algorithm SHA256
Expand-Archive -LiteralPath tools/plink2_win64.zip -DestinationPath tools/plink2
.\tools\plink2\plink2.exe --version
```

The downloaded ZIP used here had SHA-256 `1187355bca6f03ca2d9df1d145e3f940ecd80c91900c50ae66e76b6efa58d9ca`. This is the observed archive digest. For a different installation, put the executable's absolute path in PLINK2_BIN in the root .env. Restart the API. A missing tool blocks new population QC.

## From file to results

1. Open a project and choose **Add dataset**. Upload VCF, VCF.GZ or supported BCF2 with sample genotypes. Give the panel a source, species and assembly when known. Declare its origin. Unverified panels allow QC only. For a separate example, use **Create synthetic demo panel** on Population Genetics. This creates a new file. It does not replace or augment existing calls.
2. On **Population Genetics**, choose the project and panel and run PLINK QC. Inspect sample missingness, polymorphic marker counts, allele frequencies and PCA when available. JSON contains up to 100 preview variants. Download the PLINK ZIP for all markers, report and origin label.
3. Open **Breeding & Rescue** for the same dataset. A completed QC run supplies eligible IDs. Choose **Individual offspring** for one cross or **12-founder rescue** for the paired comparison. Change the seed to draw again. Changing settings leaves existing reports intact.
4. Select a saved run to inspect the settings that actually produced it. Generation charts show replicate means and min–max bands. Move the generation slider and expand the allele-frequency section for a specific marker and replicate. The JSON preserves all generations, replicate trajectories and selected marker order.

## Scope of the genotype panel

The population analysis accepts a subset of formats that can pass general upload QC. It requires sample IDs, GT calls, diploid biallelic A/C/G/T SNPs, one marker per coordinate and numeric autosomes 1–95 with optional chr prefix. It assumes those chromosome numbers really represent autosomes in this species. Sample IDs must be unique, use letters, digits, dot, underscore, colon or hyphen, and cannot be 0 or a single dot. A locus is identified by chromosome, position, REF and ALT. Hard calls are used. Phase and genotype likelihoods are ignored.

BCF support covers compressed BCF 2.2 with GT first and two allele slots. The reader screens genotype widths and allele encodings before PLINK exports a VCF for structural checks. PLINK reads the original BCF for population metrics. Mixed ploidy and ambiguous encodings are rejected. Missing and partially missing genotypes remain missing. A missing call never contributes two reference alleles.

The parser checks positive positions, declared contig lengths when available, duplicate positions and conflicting reference declarations. A plain assembly identifier and a plain VCF reference identifier must agree. Reference paths, missing assemblies and REF bases cannot be independently verified without matching reference data. No cross-assembly or cross-dataset joins occur. Use only trusted files. The local limit is 25 million sample-marker cells for QC and 50,000 loci for a per-locus offspring report. Large panels can require substantial memory. Jobs run synchronously, with a 120-second timeout per PLINK command.

## Interpret the numbers

PLINK produces [missingness, frequency and heterozygosity reports](https://www.cog-genomics.org/plink/2.0/basic_stats). The run stores exact argument arrays, executable version, input SHA-256, return codes, warnings and output digests. It verifies sample order and compares per-sample missing counts to the parsed calls. Generated variant IDs use chromosome and position. The small-sample heterozygosity report excludes monomorphic markers and uses within-panel allele frequencies. F is an estimate of excess homozygosity. Structure, inbreeding, linkage and related sampling can affect it. A negative value is permitted. Undefined values are shown as unavailable.

Two-component [PLINK PCA](https://www.cog-genomics.org/plink/2.0/strat) is exploratory. Local display rules require 4–2,000 samples with at least one call each and three or more markers meeting MAF ≥ 0.05 and missingness ≤ 10%. These are demo settings. No LD pruning, relatedness correction or ancestry classification is performed.

The custom engine is **GeneArk independent-locus Mendelian simulator 1.0**, implemented with NumPy PCG64. No SLiM runtime was detected. The model does not reconstruct ancestry or use a coalescent simulator.

- A represents REF and a represents ALT at each marker. A parent with d alternative copies passes a with probability d/2. With probabilities x and y, AA has probability (1−x)(1−y), Aa has probability x(1−y)+(1−x)y and aa has probability xy. The random draw is stored separately from this distribution. If either parental call is missing, the offspring genotype is missing. The child and each parent's summary use their own called loci, including monomorphic markers.
- Exactly 12 distinct eligible individuals enter generation zero. The initial UI selection follows file order. Donors are separately selected IDs from the same panel, external only to the founder group. They are a fixed pool, not independently verified immigrants. Fewer than 12 eligible founders blocks the comparison. A sample needs at least one complete call. Both arms use only jointly complete markers for the chosen founders and donor pool. The simulator keeps at most 128 loci evenly spaced by record order from that set. Both exclusion counts are reported.
- Default settings are 48 individuals after generation zero, 50 generations, five paired replicates and seed 42. Alternatives include 100 generations, 12–250 individuals and one to ten replicates. Generations do not overlap. Residents pair uniformly without selfing and may mate again across offspring. Each parent transmits one random allele independently at each marker. Free recombination, no mutation, no selection, no sex or age structure and no density dependence are assumed.
- Both arms share resident pairing and transmission draws for each replicate. In managed runs one parental slot is replaced in k distinct offspring each generation. For population size N and requested donor fraction f, k is 2Nf rounded to the nearest integer with ties upward. Donors are sampled uniformly with replacement. At most one donor per offspring is supported. The actual parental share is k/(2N). It is distinct from cumulative ancestry. Zero contribution gives identical paired paths. Repeated use of a single donor can reduce diversity.
- Every trajectory starts at G0. Observed H is the heterozygous genotype fraction. Expected H is the mean of 2p(1−p) over tracked loci. F_IS is 1−observed H/expected H and is undefined at zero expected H. It is not pedigree inbreeding. ALT frequencies follow the report's ordered markers. Min–max bands describe the replicates only. No fitness score, guaranteed rescue, or real-world forecast is produced.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/population/tools | PLINK version, SLiM detection and simulator identity |
| POST | /api/projects/{project_id}/synthetic-panel?seed=42 | Generate a separate labelled VCF with 24 individuals and 96 loci |
| POST | /api/population/datasets/{dataset_id}/qc | Validate and run PLINK 2 |
| GET | /api/population/datasets/{dataset_id}/runs | Dataset history |
| POST | /api/population/runs/{qc_id}/offspring | Two parent IDs in parents plus seed |
| POST | /api/population/runs/{qc_id}/rescue | founders, donors, donor_fraction, size, generations, replicates and seed |
| GET | /api/population/runs/{run_id} | Status and saved results |
| GET | /api/population/runs/{run_id}/download/report | JSON report |
| GET | /api/population/runs/{qc_id}/download/plink | PLINK outputs and report ZIP |

Use the [interactive API](http://127.0.0.1:8000/docs) for field types. Stored matrices are checksummed NumPy archives loaded without pickle. The source checksum is rechecked before new work. Archived inputs cannot launch further runs. Reports may contain sample IDs, genotype information and local executable paths. Keep them private when required.
