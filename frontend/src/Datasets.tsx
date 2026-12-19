import { useState, useEffect, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Archive,
  ArrowUpRight,
  Database,
  Download,
  FileCheck2,
  Globe2,
  RefreshCw,
  Search,
  Upload,
  X,
  Undo2,
} from "lucide-react";
import {
  api,
  type Dataset,
  type Project,
  type Results,
  type SearchSpec,
} from "./api";
import Modal from "./Modal";
import { readQC } from "./qc";
import "./datasets.css";

const date = (value: string) => new Date(value).toLocaleString();
const size = (n: number) =>
  n < 1024
    ? n + " B"
    : n < 1048576
      ? (n / 1024).toFixed(1) + " KB"
      : (n / 1048576).toFixed(2) + " MB";

function Badge({ file }: { file: Dataset }) {
  const status = readQC(file.attributes?.qc).status || "unchecked";
  return <span className={"badge " + status}>{status}</span>;
}

export function Datasets({
  projects,
  datasets,
  id,
}: {
  projects: Project[];
  datasets: Dataset[];
  id?: string;
}) {
  const [adding, setAdding] = useState(false);
  const [archived, setArchived] = useState(false);
  const [archive, setArchive] = useState<Dataset[]>();
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  useEffect(() => {
    if (archived)
      api
        .datasets(true)
        .then(setArchive)
        .catch((e) => setError(e.message));
  }, [archived]);
  const files = archived
    ? archive?.filter((d) => !id || d.project_id === id)
    : datasets;
  const shown = files?.filter((d) =>
    (d.filename + " " + d.source + " " + (d.attributes.species || ""))
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  return (
    <>
      <div className="toolbar">
        <div className="mr-auto">
          {id ? (
            <h2>Datasets</h2>
          ) : (
            <>
              <h1>Datasets & QC</h1>
              <p>
                Review file quality, source records and readiness across
                projects.
              </p>
            </>
          )}
        </div>
        {projects.length > 0 && !adding && (
          <button className="primary" onClick={() => setAdding(true)}>
            <Upload />
            Add dataset
          </button>
        )}
      </div>
      {adding && (
        <ImportPanel projects={projects} close={() => setAdding(false)} />
      )}
      {!!projects.length && (
        <div className="toolbar">
          <div className="switch tabs">
            <button aria-pressed={!archived} onClick={() => setArchived(false)}>
              Active ({datasets.length})
            </button>
            <button aria-pressed={archived} onClick={() => setArchived(true)}>
              <Archive />
              Archived
            </button>
          </div>
          <label className="search">
            <Search />
            <input
              type="search"
              aria-label="Search datasets"
              placeholder="Search datasets..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
        </div>
      )}
      {archived && error ? (
        <p role="alert">{error}</p>
      ) : !shown ? (
        <p>Loading datasets…</p>
      ) : !shown.length ? (
        <section className="empty panel">
          <div className="seed">
            <Database size={29} />
          </div>
          <h2>
            {query
              ? "No matches"
              : archived
                ? "No archived datasets"
                : "No datasets yet"}
          </h2>
          {!projects.length ? (
            <Link to="/projects">Create a project to add data</Link>
          ) : (
            !query &&
            !archived && (
              <p>Upload a file or import records from a public source.</p>
            )
          )}
        </section>
      ) : (
        shown.map((d) => (
          <Link
            key={d.id}
            className="panel fileRow"
            to={"/datasets/" + d.id + "?project=" + d.project_id}
          >
            <FileCheck2 />
            <div className="grow min-w-0">
              <strong>{d.filename}</strong>
              {d.attributes.label && (
                <p className="text-amber-800">{d.attributes.label}</p>
              )}
              <p>
                {!id &&
                  projects.find((p) => p.id === d.project_id)?.name + " · "}
                {d.format.toUpperCase()} · {size(d.size_bytes)} ·{" "}
                {new Date(d.created_at).toLocaleDateString()}
              </p>
            </div>
            <Badge file={d} />
            <ArrowUpRight size={17} />
          </Link>
        ))
      )}
    </>
  );
}

const providers = [
  ["ncbi", "nuccore", "NCBI · Nucleotides", "NC_000932.1"],
  ["ncbi", "assembly", "NCBI · Assemblies", "Arabidopsis thaliana"],
  ["ensembl", "species", "Ensembl · Species", "mouse"],
  ["ensembl", "gene", "Ensembl · Gene", "ENSG00000139618"],
  ["ensembl", "sequence", "Ensembl · Sequence", "ENST00000380152"],
  ["ena", "read_run", "ENA · Sequencing runs", "Run accession or taxon ID"],
  ["gbif", "occurrence", "GBIF · Occurrences", "Capra ibex"],
  ["gbif", "record", "GBIF · Record", "Numeric GBIF key"],
];
function ImportPanel({
  projects,
  close,
}: {
  projects: Project[];
  close: () => void;
}) {
  const navigate = useNavigate();
  const [project, setProject] = useState(projects[0].id);
  const [remote, setRemote] = useState(false);
  const [genotypes, setGenotypes] = useState(false);
  const [i, choose] = useState(0);
  const [q, setQ] = useState("");
  const [provider, kind, , example] = providers[i];
  const [results, setResults] = useState<Results & { spec: SearchSpec }>();
  const [busy, setBusy] = useState("");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  async function execute(label: string, work: () => Promise<Dataset | void>) {
    setBusy(label);
    setError("");
    setProgress(0);
    try {
      const file = await work();
      if (file)
        navigate("/datasets/" + file.id + "?project=" + file.project_id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  function search(offset: number) {
    const spec = { provider, kind, q: q.trim(), limit: 5, offset };
    execute("Looking up public records…", async () => {
      setResults({ ...(await api.lookup(spec)), spec });
    });
  }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (remote) {
      search(0);
      return;
    }
    const form = new FormData(e.currentTarget);
    execute("Uploading", () => api.upload(project, form, setProgress));
  }
  return (
    <section className="panel intake">
      <div className="flex items-center justify-between gap-2">
        <h2>Add dataset</h2>
        <button aria-label="Close import" onClick={close} disabled={!!busy}>
          <X />
        </button>
      </div>
      <form onSubmit={submit}>
        <fieldset disabled={!!busy}>
          <label>
            Project
            <select
              value={project}
              onChange={(e) => setProject(e.target.value)}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <div className="switch tabs w-fit">
            <button
              type="button"
              aria-pressed={!remote}
              onClick={() => {
                setRemote(false);
                setError("");
              }}
            >
              <Upload />
              Upload
            </button>
            <button
              type="button"
              aria-pressed={remote}
              onClick={() => {
                setRemote(true);
                setError("");
              }}
            >
              <Globe2 />
              Public sources
            </button>
          </div>
          {!remote ? (
            <>
              <label>
                File
                <input
                  required
                  name="file"
                  type="file"
                  onChange={(e) =>
                    setGenotypes(
                      /\.(vcf(\.gz)?|bcf)$/i.test(
                        e.target.files?.[0]?.name || "",
                      ),
                    )
                  }
                />
              </label>
              <p>
                FASTA, FASTQ, VCF, VCF.GZ, BCF (PLINK 2), GFF3, GTF, BED, CSV,
                TSV, JSON, GeoJSON, GeoPackage, Shapefile ZIP or GeoTIFF.
              </p>
              <details>
                <summary>Import WorldClim or Shapefile data</summary>
                <p>
                  On the{" "}
                  <a
                    href="https://www.worldclim.org/data/worldclim21.html"
                    target="_blank"
                    rel="noreferrer"
                  >
                    WorldClim download page
                  </a>
                  , select a variable and resolution. Extract the archive and
                  upload one GeoTIFF. Record version, period, resolution and URL
                  in Source. For a Shapefile, ZIP one matching .shp, .shx, .dbf
                  and preferably .prj set together.
                </p>
              </details>
              <div className="fields">
                <label>
                  Source
                  <input
                    required
                    name="source"
                    placeholder="Provider or URL"
                    maxLength={500}
                  />
                </label>
                {genotypes ? (
                  <label>
                    Genotype origin
                    <select name="origin" required defaultValue="">
                      <option value="" disabled>
                        Select origin
                      </option>
                      <option value="observed">Observed genotypes</option>
                      <option value="synthetic">
                        Synthetic genotype data — not observed biological data.
                      </option>
                      <option value="unverified">Unknown (QC only)</option>
                    </select>
                  </label>
                ) : (
                  <label>
                    FASTA molecule
                    <select name="molecule">
                      <option value="auto">Infer nucleotide alphabet</option>
                      <option>DNA</option>
                      <option>RNA</option>
                      <option value="protein">Protein</option>
                    </select>
                  </label>
                )}
                {!genotypes && (
                  <label>
                    Input origin
                    <select name="origin" defaultValue="unverified">
                      <option value="unverified">User supplied</option>
                      <option value="synthetic">DEMO / SYNTHETIC DATA</option>
                    </select>
                  </label>
                )}
                {["Species", "Assembly", "Accession", "DOI", "Licence"].map(
                  (field, j) => (
                    <label key={field}>
                      {field}
                      <input
                        name={field.toLowerCase()}
                        maxLength={[150, 150, 200, 200, 500][j]}
                        placeholder="Optional"
                      />
                    </label>
                  ),
                )}
              </div>
              <button className="primary">
                <Upload />
                Upload and validate
              </button>
            </>
          ) : (
            <>
              <div className="fields">
                <label>
                  Public source
                  <select
                    value={i}
                    onChange={(e) => {
                      choose(+e.target.value);
                      setQ("");
                      setResults(undefined);
                      setError("");
                    }}
                  >
                    {providers.map((v, n) => (
                      <option value={n} key={v[2]}>
                        {v[2]}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Search query
                  <input
                    required
                    value={q}
                    placeholder={example}
                    maxLength={160}
                    onChange={(e) => {
                      setQ(e.target.value);
                      setResults(undefined);
                    }}
                  />
                </label>
              </div>
              <button className="primary">
                <Search />
                Search source
              </button>
              {results && (
                <div className="mt-5">
                  <p>
                    {results.records.length}{" "}
                    {results.records.length === 1 ? "result" : "results"} on
                    this page · {date(results.retrieved_at)}
                  </p>
                  {results.records.map((r, n) => {
                    const acc =
                      kind === "nuccore"
                        ? r.accessionversion || r.caption
                        : kind === "sequence"
                          ? r.id
                          : null;
                    return (
                      <div className="sourceRow" key={n}>
                        <div className="grow min-w-0">
                          <strong>
                            {String(
                              r.title ||
                                r.scientificName ||
                                r.display_name ||
                                r.name ||
                                r.assemblyname ||
                                r.run_accession ||
                                r.id ||
                                r.key,
                            )}
                          </strong>
                          <p>
                            {String(
                              r.accessionversion ||
                                r.assemblyaccession ||
                                r.scientific_name ||
                                r.assembly ||
                                r.license ||
                                r.description ||
                                r.desc ||
                                "",
                            )}
                          </p>
                          <details>
                            <summary>Record metadata</summary>
                            <pre>{JSON.stringify(r, null, 2)}</pre>
                          </details>
                        </div>
                        {!!acc && (
                          <button
                            type="button"
                            className="secondary"
                            onClick={() =>
                              execute("Retrieving FASTA…", () =>
                                api.acquire(project, {
                                  ...results.spec,
                                  kind: "fasta",
                                  q: String(acc),
                                  offset: 0,
                                }),
                              )
                            }
                          >
                            Import FASTA
                          </button>
                        )}
                        {kind === "assembly" && !!r.assemblyaccession && (
                          <a
                            className="secondary"
                            target="_blank"
                            rel="noreferrer"
                            href={
                              "https://www.ncbi.nlm.nih.gov/datasets/genome/" +
                              encodeURIComponent(String(r.assemblyaccession)) +
                              "/"
                            }
                          >
                            Download at NCBI ↗
                          </a>
                        )}
                        {kind === "occurrence" && (
                          <button
                            type="button"
                            className="secondary"
                            onClick={() =>
                              execute("Retrieving record…", () =>
                                api.acquire(project, {
                                  ...results.spec,
                                  kind: "record",
                                  q: String(r.key),
                                  offset: 0,
                                }),
                              )
                            }
                          >
                            Import record
                          </button>
                        )}
                      </div>
                    );
                  })}
                  <div className="flex flex-wrap gap-4 mt-4">
                    {!!results.records.length && (
                      <button
                        type="button"
                        className="secondary"
                        onClick={() =>
                          execute("Retrieving metadata…", () =>
                            api.acquire(project, results.spec),
                          )
                        }
                      >
                        Import page as JSON
                      </button>
                    )}
                    {results.spec.offset > 0 && (
                      <button
                        type="button"
                        onClick={() => search(results.spec.offset - 5)}
                      >
                        Previous
                      </button>
                    )}
                    {results.more && (
                      <button
                        type="button"
                        onClick={() => search(results.spec.offset + 5)}
                      >
                        Next
                      </button>
                    )}
                  </div>
                </div>
              )}
            </>
          )}
        </fieldset>
      </form>
      {busy && (
        <div role="status" className="mt-4">
          {busy === "Uploading"
            ? progress === 100
              ? "Validating file…"
              : "Uploading " + progress + "%"
            : busy}
          <progress
            className="block w-full"
            value={
              busy === "Uploading" && progress < 100 ? progress : undefined
            }
            max={100}
          />
        </div>
      )}
      {error && (
        <p role="alert" className="mt-3">
          {error}
        </p>
      )}
    </section>
  );
}

export function DatasetPage() {
  const { id } = useParams();
  const [file, setFile] = useState<Dataset>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  useEffect(() => {
    api
      .dataset(id!)
      .then(setFile)
      .catch((e) => setError(e.message));
  }, [id]);
  async function run(action: "validate" | "archive" | "restore") {
    setBusy(true);
    setError("");
    setConfirm(false);
    try {
      setFile(await api.action(id!, action));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const a = file?.attributes,
    report = readQC(a?.qc);
  return (
    <>
      <Link className="inline-flex gap-2 items-center mb-5" to="/datasets">
        <ArrowLeft size={16} />
        Datasets & QC
      </Link>
      {error && <p role="alert">{error}</p>}
      {!file && !error && <p>Loading dataset…</p>}
      {file && a && (
        <>
          <section className="panel p-6 mb-5">
            <div className="flex gap-3 items-center">
              <Badge file={file} />
              {a.archived_at && <b>Archived</b>}
              <small>
                {file.format.toUpperCase()} · {size(file.size_bytes)}
              </small>
            </div>
            <h1 className="text-2xl my-4">{file.filename}</h1>
            {file.attributes.origin === "synthetic" && (
              <div className="demoFlag">DEMO / SYNTHETIC DATA</div>
            )}
            {a.label && <p className="text-amber-800 mb-4">{a.label}</p>}
            {!a.archived_at &&
              ["vcf", "vcf.gz", "bcf"].includes(file.format) && (
                <Link
                  className="block mb-4"
                  to={"/population?dataset=" + file.id}
                >
                  Open Population Genetics →
                </Link>
              )}
            <div className="flex flex-wrap gap-4">
              {!a.archived_at && (
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => run("validate")}
                >
                  <RefreshCw />
                  Validate
                </button>
              )}
              <a
                className="secondary inline-flex gap-2 items-center"
                href={api.download(file.id)}
              >
                <Download size={17} />
                Download
              </a>
              {a.archived_at ? (
                <button disabled={busy} onClick={() => run("restore")}>
                  <Undo2 />
                  Restore
                </button>
              ) : (
                <button disabled={busy} onClick={() => setConfirm(true)}>
                  <Archive />
                  Archive
                </button>
              )}
            </div>
            {busy && <p role="status">Updating dataset…</p>}
          </section>
          <div className="quality">
            <section className="panel p-6">
              <h2>Quality report</h2>
              {report.message && <p role="status">{report.message}</p>}
              {(report.hasEvidence || report.readiness || report.checked_at) && (
                <>
                  {report.checked_at && <p className="mb-4">Checked {date(report.checked_at)}</p>}
                  {(report.readiness || a.archived_at) && <div className={"readiness " + report.status}>
                    <b>Downstream use</b>
                    <div>{a.archived_at ? "Archived" : report.readiness}</div>
                  </div>}
                  {report.errors.map((m, i) => (
                    <p className="mt-3" role="alert" key={i}>
                      {m}
                    </p>
                  ))}
                  {report.warnings.map((m, i) => (
                    <p className="mt-3 text-amber-800" key={i}>
                      {m}
                    </p>
                  ))}
                  <dl>
                    {Object.entries(report.summary).map(([k, v]) => (
                      <div key={k}>
                        <dt>{k.replaceAll("_", " ")}</dt>
                        <dd>{v}</dd>
                      </div>
                    ))}
                  </dl>
                  <small>
                    Structural checks only. Confirm biological or spatial
                    suitability separately.
                  </small>
                </>
              )}
            </section>
            <section className="panel p-6">
              <h2>Provenance</h2>
              <Link to={"/projects/" + file.project_id}>Open project →</Link>
              <dl>
                {Object.entries({
                  Source: file.source,
                  Species: a.species,
                  Assembly: a.assembly,
                  Accession: a.accession,
                  DOI: a.doi,
                  Licence: a.licence || "Unspecified",
                  Uploaded: date(file.created_at),
                  Retrieved: a.retrieved_at && date(a.retrieved_at),
                  Provider: a.provider,
                  Query: a.query,
                  Collection: a.kind,
                  Offset: a.offset,
                  Limit: a.limit,
                  Bytes: file.size_bytes,
                  "SHA-256": file.sha256,
                  "QC job": report?.job_id,
                }).map(([k, v]) =>
                  v !== undefined && v !== "" ? (
                    <div key={k}>
                      <dt>{k}</dt>
                      <dd>{v}</dd>
                    </div>
                  ) : null,
                )}
              </dl>
            </section>
          </div>
          {confirm && (
            <Modal title="Archive dataset?" close={() => setConfirm(false)}>
              <p>
                The file and its provenance will remain available in Archived.
                You can restore it at any time.
              </p>
              <button className="primary mt-5" onClick={() => run("archive")}>
                Confirm archive
              </button>
            </Modal>
          )}
        </>
      )}
    </>
  );
}
