# Genetic Rescue OS | Eight-hour Antigravity master prompt

## 1. Build a working local application
Act as the implementation engineer for a five-person SDG-02 team. Inspect the current repository and start implementing now. Deliver working files, tests, launch instructions and measured results. Do not spend the session writing another proposal. Preserve unrelated files and working changes.

### Work mode and deadline
Use the role specified in the launch message. If none is given, use SOLO and implement all sections in one workspace. In team mode use one of UI, CORE, DNA, POP or MAP. Read the full contract but edit only the owner's paths. CORE publishes shared interfaces and integrates changes. Communicate contract changes in writing before changing callers.

Record the shared start, deadline, owner and time zone in SPRINT.md. If no time is supplied, use the current local time and add eight hours once. Reuse that deadline after every restart. Check elapsed time at milestones. A human timekeeper enforces the cutoff. Do not wait for a milestone if work finishes early.

### Deliverable and scope
Create a local web workbench. A researcher or judge opens a case, assigns two corresponding DNA records, chooses a documented scenario, runs analysis, inspects results and downloads EVAL_REPORT.md and Research_Report.pdf for the same run.

Prioritize real FASTA alignment, input provenance, repeatable population comparisons, a working climate map and honest exports. Preserve the judges' full requirement list. Scope the safety component to review of supplied audit evidence. Live guide discovery, scoring and multiplex design are outside this build. Never mark the official live test passed from imported results.

### Clock and recovery
By 00:30 freeze shared schemas. By 01:00 boot the project. By 02:00 finish an upload-to-result path. By 03:00 show independent module outputs. By 04:00 integrate a case. By 05:00 generate both exports. By 06:00 test changed input. At 06:30 stop adding features. At 07:30 freeze code. At 08:00 hand over the last working build with gaps listed.

At every checkpoint update progress/<role>.md with tested commands, changed files, current blockers and the next action. If a dependency is unavailable, preserve completed work, report the exact failure and continue independent tasks. Do not generate fake scientific output or claim unrun tests passed.

### First 30 minutes
Check Git state, installed Node and Python, MAFFT, database reachability and usable local inputs. CORE records the shared start time once. Other roles use that time and their own progress files. If behind schedule, cut animations, cloud deployment, Gemini, remote refresh and saved accounts first. Keep guest access and explicit failure states.

## 2. Freeze the architecture and run contract
Use a single repository with a React, Vite and TypeScript client, Tailwind styles, a FastAPI and Pydantic API, one Python worker, MongoDB and a private local data volume. Use existing compatible dependencies when possible. Keep the local path independent of paid services.

### File ownership
- UI owns web/ including routing, forms, Recharts, Leaflet, result tabs and browser checks.
- CORE owns api/, worker/, shared/, reports/, scripts/, compose.yaml, .env.example, README.md and SPRINT.md. Keep engine imports behind stable interfaces.
- DNA owns engines/genomics/, engines/audit/ and tests/dna/. POP owns engines/population/ and tests/population/. MAP owns engines/habitat/ and tests/habitat/. Each owner documents dependencies in their own directory. CORE consolidates and locks them.
- Keep original inputs, generated reports and local caches out of Git. Save examples under fixtures/ by owner with explicit synthetic or sourced labels. Never overwrite a teammate's module during integration.

### Shared interface
Each engine implements analyze(context, output_dir) and returns a JSON-serializable result. Context contains runId, input file keys resolved by the server, dataset versions, parameters and seed. Prefer null with reasons for unavailable measurements. Reject NaN and Infinity before serialization.
```json
{
  "schemaVersion": 1, "runId": "R17", "module": "genomics",
  "state": "blocked", "metrics": {}, "artifacts": [],
  "warnings": ["ALIGNER_UNAVAILABLE"], "elapsedMs": null
}
```
The JSON is an example contract only. Keep module states queued, running, complete, blocked or failed. Keep the scientific verdict separate. Save per-task timing, peak memory when measurable, tool version, parameters and file hashes. A completed task can still fail its scientific benchmark.

### Persistence
Store sessions, cases, datasets, runs, tasks and artifacts in MongoDB. Use ownerId, caseId, runId and datasetId to link records. Store files under generated private keys. Record source, version, date, licence, checksum, file size and synthetic flag. A new input creates a new immutable run snapshot.

### Shared configuration
Create .env.example with empty or local-only values for MONGODB_URI, DATA_DIR, MAFFT_BIN, SESSION_SECRET, MAX_UPLOAD_BYTES and WORKER_TIMEOUT_SECONDS. Validate configuration at startup. Add a local manifest import for data packages. A missing optional token must not break the guest flow.

## 3. Implement the user journey and API
UI and CORE should connect the first real request before adding visual polish. Build one workspace with a case selector, a setup form and tabs for Genome, Safety, Population, Habitat and Reports. Keep the current run ID, data origin and completion status visible on every tab.

### User experience
Start with Judge Demo using an isolated, expiring session. Allow saved accounts only after the main flow works. Use a white background, navy headings, teal actions and labelled status icons. Include responsive tables, keyboard navigation, clear units and legible legends. Avoid placeholder charts and hardcoded success banners.

Ask for project name, species A, living relative B, focal species, study area and two FASTA records. Let the user assign A and B explicitly. Show available regional packages, missing inputs, founder preset, generation count, trials, seed and warming. Offer a one-click live preset of 12 founders, 50 generations and +2.5 degrees Celsius. Support 50 to 100 generations.

### Routes under /api
```text
GET  /health                 API, database, worker and tools
POST /auth/demo              Create guest session
POST /cases                  Save case and return caseId
POST /cases/{id}/files       Multipart upload with record roles
GET  /datasets               List available reference packages
POST /cases/{id}/runs        Return HTTP 202 and runId
GET  /runs/{id}              Return status, metrics and warnings
GET  /runs/{id}/results      Filter by module and page
POST /runs/{id}/exports      Create PDF and Markdown for this run
GET  /files/{artifactId}     Download after ownership check
```
Use a same-origin development proxy. Validate payloads, enforce upload limits, generate storage names, keep secrets server-side and check ownership on every case, run and file. Return structured field errors on invalid uploads. Do not pass user strings through a shell.

### Execution
Claim queued work atomically with a worker ID and lease. Poll progress every two seconds until terminal. Prevent duplicate jobs on double-click. Preserve completed tasks after a failure. Recover stale leases with a bounded retry. A fresh run must never display a previous run's data.

### Example run request
```json
{
  "pairIds": ["A01", "B01"], "regionId": "REG01",
  "founders": 12, "generations": 50, "trials": 400,
  "seed": 628, "warmingC": [0, 2.5], "preset": "synthetic"
}
```

## 4. Implement DNA comparison and evidence review
DNA owns these modules. Use Biopython for parsing and a real installed MAFFT executable for alignment. Keep the independent population and habitat modules available if sequence analysis is blocked.

### Validate and compare
Accept two single-record files or one two-record FASTA. Check headers, empty sequences, duplicate identifiers, valid IUPAC DNA symbols, record assignment and configured size limits. Count ambiguous letters. Record species, versioned accessions, lengths and SHA-256 checksums. Preserve unverified orthology as an explicit warning.

Run MAFFT on the actual uploaded records with a timeout, argument list, temporary directory and error capture. Save the aligned FASTA, version, settings, stderr summary and elapsed time. If the executable fails or is missing, surface the cause. Do not substitute an LLM or a character-by-character shortcut.

Track one-based positions independently for each ungapped input. A gap gets a null source position. Calculate identity as exact A/C/G/T matches divided by comparable unambiguous pairs. Show the denominator and counts excluded. A zero denominator returns unavailable. Group adjacent gaps into events relative to A. Export differences.csv.

### Explain evidence
Show clickable alignment columns and synchronized source positions. Use genomic coordinates only when mapping to a compatible assembly exists. With verified coding annotation and frame, classify supported coding changes. Separate observed differences, amino-acid consequences, functional evidence and population frequency. Missing data cannot establish fixation, neutrality or biological benefit.

### Read-only safety evidence
Allow authorized, pre-existing audit results to be attached as a separate artifact with provenance, scope, input IDs and version. Check whether the evidence matches this case. Show supplied findings and missing fields exactly as recorded. Label the view Imported evidence. A stale or absent report must never display as a clean screen or satisfy the live analysis requirement.

### Tests
Cover malformed headers, duplicates, ambiguous bases, unequal lengths, a known gap, a missing tool and a changed record. Assert coordinate mapping, output checksums and failure states. Run one withheld pair only after integration. Use test fixtures strictly for tests and rehearsal.

### Minimum viewer
Return summary counts immediately after completion. Support a paged alignment window with match, mismatch, ambiguity and gap labels. Selecting a difference must highlight both input positions. Offer the actual alignment and table for download from the same run.

## 5. Implement the population simulator
POP owns the simulator and its tests. Use NumPy for an individual-based educational model. State assumptions in the UI and both reports. Start with 12 diploid founders. If verified genotypes are unavailable, label all synthetic founder results as simulations throughout.

### Design a fair comparison
Create one founder population per trial, then copy it to random mating and rescue. Use matched seeds and common environmental assumptions. Record trial count, loci, allele frequencies, carrying capacity, random seed and the rescue schedule. Keep run settings editable and visible.

For a reproducible rehearsal, offer an explicitly synthetic preset with 16 binary loci, allele probability 0.5, capacity 24 and seed 628. Run 50 smoke-test trials, then try 400 trials per arm if the measured runtime permits. This preset is not a claim about a particular species.

For each generation, draw a Poisson offspring count with mean 1.08 times current size, capped at capacity. Treat fewer than two breeding individuals as irreversible loss under this definition. Select two distinct parents at random per offspring. Inherit one copy per parent per locus. Track ancestry labels for distinct founder copies. For the rescue arm only, add two unrelated simulated newcomers after generations 5, 15 and 25 when the trial is still viable and two places remain.

### Measurements
Store generations 0 through the selected horizon. Compute observed heterozygosity H as the share of valid genotype pairs with different alleles. Estimate inbreeding F from the proportion of pairs tracing to the same ancestral copy under the stated founder assumptions. Report living population size, survivors and cumulative loss probability. Use all trials for loss and surviving trials for H and F. Return null when no trials survive.

Plot both arms with counts and uncertainty. Compare H and loss at generation 50 even for longer runs. Report both actual differences. Never tune parameters or select a seed after seeing the outcome to force success. Extra individuals also affect population size. The preset cannot isolate the genetic cause of survival changes.

### Tests
Check identical starts, reproducibility, irreversible loss, zero survivors, H and F between zero and one, non-decreasing cumulative loss and 51 time points for a 50-generation run. Export population.csv with run ID, arm, generation, trial count, H, F, N and loss probability.

### Reviewer check
Report rescue minus baseline, survivor counts and paired bootstrap intervals at generation 50. Label percentage-point changes separately from relative changes. Include the declared loss rule, seed and trial count. If uncertainty spans zero, explain that the estimated direction is uncertain.

## 6. Implement habitat and climate scenarios
MAP owns a regional habitat comparison and its tests. CORE supplies a local dataset registry. Prefer one verified small region. Do not block the demo on downloading an entire global dataset, creating cloud accounts or waiting for external API credentials.

### Prepare compatible inputs
Use local NCBI RefSeq or Zoonomia records for gene metadata where available. For ecology, register permitted GBIF occurrences, IUCN assessment context and WorldClim temperature and precipitation layers. Preserve original citations, dates, units, resolution, licences and checksums. Make remote refresh optional. Display missing packages and never substitute another species.

Check focal species, coordinates, dates and uncertainty. Exclude duplicates and unsuitable records. Aggregate sensitive locations. Use Rasterio and GeoPandas to clip and align layers, check coordinate systems, handle missing cells and convert units before applying temperature changes. Keep the original layer immutable.

### Show a real recalculation
Fit a transparent baseline climate envelope on cleaned training observations. For a prototype, use the middle 90 percent of temperature and rainfall values. Hold out a spatial block for evaluation. If coverage is too sparse, mark the estimate unavailable. Provide a clearly labelled synthetic grid only for testing the display.

Classify cells with the same fixed rule at baseline and after adding 2.5 degrees Celsius to temperature once. Keep rainfall unchanged. Compute stable, lost and gained area in square kilometres using an equal-area projection or actual cell areas. Render both views with Leaflet, offline boundaries, legend and source details. Reset must restore baseline exactly.

### Connect the ecology to the case
Use the same case and climate IDs across population and habitat. If an explicit density assumption exists, derive a scenario capacity from suitable area and run both arms under that capacity. Otherwise label the population comparison independent. For a sourced food-resource layer, report suitable-area overlap. For carbon density, sum density times matching cell area. Describe stock overlap separately from carbon sequestration. Disclose missing layers.

### Tests
Verify the change is applied once, area units are correct and no-data cells stay excluded. Confirm stable plus lost equals baseline, and stable plus gained equals warmed area. Never infer modern suitability for an extinct species from the living relative's map.

### Files for the map
Save an area summary, a regional boundary GeoJSON and the scenario metadata. Show layer dates, spatial resolution, the number of usable records and the reason if coverage is insufficient.

## 7. Integrate, test and hand over
CORE integrates the modules. All owners repair their own failing checks. Deliver a runnable local demo with clear missing-input messages. The app should remain useful when the laptop is offline after dependencies and permitted datasets have been prepared.

### Reporting and acceptance
Freeze run.json once tasks reach terminal states. Build the dashboard, EVAL_REPORT.md and Research_Report.pdf from the same data using Markdown templates and ReportLab. Include dataset IDs and hashes, input origin, method versions, runtime, warnings, mapped evidence, scenario assumptions, generation-50 benchmark, habitat changes and missing work. Exclude secrets and sensitive locations.

Distinguish app readiness from judge acceptance. INVALID INPUT means validation failed. BLOCKED means required data or tools prevent execution. PARTIAL means some required work is missing. FAIL means a measured required check failed. Show all reasons, including pending checks. A successful export never establishes scientific acceptance.

At generation 50 require higher H and lower extinction probability in rescue for a favourable benchmark. If either value is missing, report unevaluated. If either comparison fails, report the actual failure. Never award an overall PASS for synthetic fixtures, missing live evidence or a read-only safety audit.

### Run these checks before delivery
Exercise a new case in the browser, invalid input, a changed pair, a stopped worker, a missing reference, a repeated seed and the +2.5 control. Check that rerunning does not mix artifacts. Confirm both downloads open and identical run IDs and measurements appear in the user interface and files. Record the actual test results in TEST_RESULTS.md.

Provide .env.example, lockfiles, local startup scripts and a README with tested commands. Prefer Docker Compose for web, API, worker and MongoDB. If Docker is unavailable, document and test a native path. Include health checks, persistent data mounts, local-only defaults and a restart procedure. Keep Gemini disabled by default. Never send raw uploads to an AI provider.

### Launch contract
Target one root command, docker compose up --build, and one browser URL, http://localhost:5173. Put the API behind /api. Supply scripts/smoke.py for a guest run and artifact checks. Test the command and publish the actual URL if the repository requires a different port.

### Finish
Run frontend type checks and production build, Python tests and an end-to-end smoke test. If they fail, fix and rerun within the timebox. Summarize the working URL, startup command, changed files, tested paths, untested paths, missing requirements and demo sequence. Stop at the shared cutoff and report remaining work honestly.
