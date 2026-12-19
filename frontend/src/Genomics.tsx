import { useEffect, useState, type FormEvent } from "react";
import { readQC } from "./qc";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  Download,
  GitCompareArrows,
  History,
  Play,
} from "lucide-react";
import { base, request, type Project, type Dataset } from "./api";
import "./genomics.css";

const path = "/api/comparisons";
interface Capabilities {
  mafft: string | null;
  install: string | null;
  blastn: string | null;
  blastp: string | null;
  snpeff: string | null;
  annotation_block: string | null;
  database: string | null;
}
interface Input {
  dataset_id: string;
  record_id: string;
  filename: string;
  start: number;
  end: number;
  molecule: string;
  sha256: string;
}
interface Run {
  id: string;
  project_id: string;
  created_at: string;
  status: string;
  error: string | null;
  version: string;
  provenance: { inputs: Input[]; stderr?: string; exit_code?: number };
}
interface Difference {
  start: number;
  end: number;
  reference: string;
  query: string;
  kind: string;
  reference_record_position: number | null;
  review: string;
  verified_contig?: string;
  verified_position?: number;
  consequences: { terms: string[]; impact: string; raw: string }[];
}
interface Report extends Run {
  label?: string;
  parameters: unknown;
  statistics: Record<string, number>;
  differences: Difference[];
  rows: string[];
  warnings: string[];
  coordinates: string;
  scoring: string;
  interpretation: string;
  alignment_sha256: string;
  blast: {
    tool: string;
    status: string;
    version?: string;
    hit?: Record<string, string>;
  };
  annotation: {
    status: string;
    reason?: string;
    database?: string;
    version?: string;
  };
}

export function Genomics({
  projects,
  datasets,
}: {
  projects: Project[];
  datasets: Dataset[];
}) {
  const { runId } = useParams();
  const [project, setProject] = useState(projects[0]?.id || "");
  const [tools, setTools] = useState<Capabilities>();
  const [history, setHistory] = useState<Run[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  useEffect(() => {
    if (!runId)
      request<Capabilities>(path + "/tools")
        .then(setTools)
        .catch((e) => setError(e.message));
  }, [runId]);
  useEffect(() => {
    let active = true;
    if (!runId && project)
      request<Run[]>(path + "?project_id=" + project)
        .then((rows) => {
          if (active) setHistory(rows);
        })
        .catch((e) => setError(e.message));
    return () => {
      active = false;
    };
  }, [project, runId]);
  if (runId) return <Results id={runId} />;
  const files = datasets.filter(
    (d) => {
      const qc = readQC(d.attributes?.qc);
      return d.project_id === project &&
      d.format === "fasta" &&
      qc.summary.records === 1 && typeof qc.summary.molecule === "string" &&
      ["valid", "warning"].includes(qc.status ?? "");
    },
  );
  async function launch(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    function input(prefix: string) {
      const value = (key: string) => String(form.get(prefix + key) || "");
      return value("file")
        ? {
            dataset_id: value("file"),
            start: Number(value("start")) || undefined,
            end: Number(value("end")) || undefined,
          }
        : {
            fasta: value("text"),
            molecule: value("type"),
            origin: value("origin") || "unverified",
          };
    }
    setBusy(true);
    setError("");
    try {
      const run = await request<Run>(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_id: project,
          reference: input("Reference"),
          query: input("Query"),
          annotate: form.has("annotate"),
        }),
      });
      navigate("/genomics/" + run.id + "?project=" + project);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <div className="genomics">
      <h1>Comparative Genomics</h1>
      <p>
        Align two genes or selected regions in forward orientation. Up to 10,000
        residues per input.
      </p>
      <div className="engines">
        <span className={"badge " + (tools?.mafft ? "valid" : "warning")}>
          {!tools
            ? "Checking MAFFT…"
            : tools.mafft
              ? "MAFFT " + tools.mafft
              : "MAFFT blocked"}
        </span>
        <span>BLASTn {tools?.blastn || "unavailable"}</span>
        <span>BLASTp {tools?.blastp || "unavailable"}</span>
        <span>SnpEff {tools?.snpeff || "unavailable"}</span>
      </div>
      {tools?.install && (
        <p role="alert" className="panel p-5 mb-4">
          {tools.install}
        </p>
      )}
      {!projects.length ? (
        <Link to="/projects">Create a project to start a comparison</Link>
      ) : (
        <>
          <form className="panel intake" onSubmit={launch}>
            <fieldset disabled={busy}>
              <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
                <h2 className="flex items-center gap-2">
                  <GitCompareArrows color="var(--accent)" />
                  Pairwise alignment
                </h2>
                <select
                  aria-label="Project"
                  className="projectSelect"
                  value={project}
                  onChange={(e) => {
                    setProject(e.target.value);
                    setError("");
                  }}
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div key={project} className="pair">
                <Sequence label="Reference" files={files} index={0} />
                <Sequence label="Query" files={files} index={1} />
              </div>
              <p className="my-4">
                Only checked, single-record FASTA files are listed. Pasted
                sequences will be saved in this project.
              </p>
              {tools?.snpeff ? (
                <label className="check">
                  <input type="checkbox" name="annotate" />
                  Request SnpEff predictions for eligible DNA substitutions (
                  {tools.database})
                </label>
              ) : (
                <details>
                  <summary>Why is annotation unavailable?</summary>
                  <p>{tools?.annotation_block}</p>
                </details>
              )}
              <button className="primary mt-3" disabled={!tools?.mafft || busy}>
                <Play />
                {busy ? "Running comparison…" : "Run comparison"}
              </button>
              {busy && (
                <progress
                  aria-label="Running comparison"
                  className="block mt-4 w-full"
                />
              )}
            </fieldset>
          </form>
          <h2 className="flex gap-2 items-center mb-4">
            <History size={20} />
            Comparison history
          </h2>
          {!history.length && <p>No comparisons in this project yet.</p>}
          {history.map((r) => (
            <Link
              className="fileRow panel"
              key={r.id}
              to={"/genomics/" + r.id + "?project=" + project}
            >
              <div className="grow min-w-0">
                <strong>
                  {r.provenance.inputs.map((i) => i.record_id).join(" / ")}
                </strong>
                <p>
                  {new Date(r.created_at).toLocaleString()} · MAFFT {r.version}
                </p>
              </div>
              <span
                className={
                  "badge " + (r.status === "completed" ? "valid" : "warning")
                }
              >
                {r.status}
              </span>
              <ArrowRight size={18} />
            </Link>
          ))}
        </>
      )}
      {error && (
        <p className="panel p-4 mt-3" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

function Sequence({
  label,
  files,
  index,
}: {
  label: string;
  files: Dataset[];
  index: number;
}) {
  const [id, select] = useState(files[index]?.id || "");
  const d = files.find((f) => f.id === id);
  const { summary } = readQC(d?.attributes?.qc);
  const length = typeof summary.total_length === "number" ? summary.total_length : undefined;
  return (
    <section className="sequence">
      <h3>{label}</h3>
      <select
        aria-label={label + " input"}
        name={label + "file"}
        value={id}
        onChange={(e) => select(e.target.value)}
      >
        <option value="">Paste sequence</option>
        {files.map((f) => (
          <option key={f.id} value={f.id}>
            {f.filename} · {f.id.slice(0, 6)}
          </option>
        ))}
      </select>
      {d ? (
        <div key={id}>
          {d.attributes.origin === "synthetic" && (
            <div className="demoFlag">DEMO / SYNTHETIC DATA</div>
          )}
          <p className="my-4">
            {summary.molecule} · {length === undefined ? "Length unavailable" : length.toLocaleString() + " residues"} ·{" "}
            <Link to={"/datasets/" + id}>Inspect QC</Link>
          </p>
          <div className="flex gap-3">
            <label>
              Start
              <input
                type="number"
                defaultValue={1}
                name={label + "start"}
                min={1}
                max={length}
                required
              />
            </label>
            <label>
              End
              <input
                type="number"
                defaultValue={length === undefined || length > 10000 ? "" : length}
                name={label + "end"}
                min={1}
                max={length}
                required
                placeholder="Choose end"
              />
            </label>
          </div>
          <p>One-based, inclusive record positions.</p>
        </div>
      ) : (
        <>
          <select aria-label={label + " molecule"} name={label + "type"}>
            <option>DNA</option>
            <option>RNA</option>
            <option value="protein">Protein</option>
          </select>
          <textarea
            aria-label={label + " sequence"}
            name={label + "text"}
            required
            rows={5}
            maxLength={50000}
            spellCheck={false}
            placeholder="One FASTA record or a raw sequence"
          />
          <label>
            Input origin
            <select name={label + "origin"}>
              <option value="unverified">User supplied</option>
              <option value="synthetic">DEMO / SYNTHETIC DATA</option>
            </select>
          </label>
        </>
      )}
    </section>
  );
}

function Results({ id }: { id: string }) {
  const [r, set] = useState<Report>();
  const [error, fail] = useState("");
  const [page, go] = useState(0);
  const [prioritize, setPrioritize] = useState(false);
  useEffect(() => {
    let active = true;
    let timer: number;
    function load() {
      request<Report>(path + "/" + encodeURIComponent(id))
        .then((run) => {
          if (active) {
            set(run);
            if (run.status === "running") timer = window.setTimeout(load, 3000);
          }
        })
        .catch((e) => fail(e.message));
    }
    load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id]);
  const back = (
    <Link
      className="inline-flex items-center gap-2 mb-5"
      to={"/genomics" + location.search}
    >
      <ArrowLeft size={16} />
      Comparisons
    </Link>
  );
  if (!r || r.status !== "completed")
    return (
      <>
        {back}
        <section className="panel p-6">
          <h2>{r?.status || "Comparison"}</h2>
          <p role={error || r?.error ? "alert" : "status"}>
            {error || r?.error || "Loading comparison…"}
          </p>
          <pre>{r?.provenance.stderr}</pre>
        </section>
      </>
    );
  const s = r.statistics,
    h = r.blast.hit;
  const groups = ["prediction available", "unannotated", "uncertain"];
  const ordered = prioritize
    ? [...r.differences].sort(
        (a, b) => groups.indexOf(a.review) - groups.indexOf(b.review),
      )
    : r.differences;
  return (
    <div className="genomics">
      {back}
      {r.label && <div className="demoFlag">{r.label}</div>}
      <details className="panel intake">
        <summary>Completed · Parameters, tool versions and provenance</summary>
        <pre>
          {JSON.stringify(
            { parameters: r.parameters, provenance: r.provenance },
            null,
            2,
          )}
        </pre>
      </details>
      <div className="flex flex-wrap justify-between gap-3 items-center">
        <div>
          <h1>Alignment report</h1>
          <p>
            MAFFT {r.version} · {new Date(r.created_at).toLocaleString()}
          </p>
        </div>
        <div className="flex gap-2">
          {["alignment", "report"].map((k) => (
            <a
              key={k}
              className="secondary flex items-center gap-2"
              href={base + path + "/" + id + "/download/" + k}
            >
              <Download size={16} />
              {k === "alignment" ? "Alignment FASTA" : "Report JSON"}
            </a>
          ))}
        </div>
      </div>
      <div className="metrics">
        {[
          ["Aligned length", s.aligned_length],
          ["Identity", s.identity_percent + "%"],
          ["Similarity", s.similarity_percent + "%"],
          ["Gap columns", s.gap_columns],
          ["Conserved", s.conserved_columns],
          ["Variable", s.variable_columns],
        ].map(([k, v]) => (
          <div key={k} className="panel">
            <small>{k}</small>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <section className="panel p-6 mb-5">
        <h2>Aligned sequences</h2>
        {r.provenance.inputs.map((i, n) => (
          <p key={n}>
            {n ? "Query" : "Reference"} ·{" "}
            <Link to={"/datasets/" + i.dataset_id}>{i.filename}</Link> ·{" "}
            {i.record_id} · {i.start}–{i.end} · {i.molecule}
          </p>
        ))}
        <pre className="alignment">
          {"Ref  " +
            r.rows[0] +
            "\n     " +
            Array.from(r.rows[0], (a, i) =>
              a === r.rows[1][i] ? "|" : " ",
            ).join("") +
            "\nQry  " +
            r.rows[1]}
        </pre>
        <p>{r.scoring}</p>
        {r.warnings.map((w) => (
          <p className="mt-2 text-amber-800" key={w}>
            {w}
          </p>
        ))}
      </section>
      <section className="panel p-6 mb-5">
        <h2>Observed differences ({r.differences.length})</h2>
        <p>{r.coordinates}</p>
        {r.differences.length > 0 && (
          <div className="my-3">
            <label className="flex gap-2 items-center">
              <input
                type="checkbox"
                checked={prioritize}
                onChange={(e) => {
                  setPrioritize(e.target.checked);
                  go(0);
                }}
              />
              Group by evidence for review
            </label>
            {prioritize && (
              <p>
                Predictions first, then unannotated observations, then uncertain
                differences. This order reflects available evidence only.
              </p>
            )}
          </div>
        )}
        {!r.differences.length ? (
          <p className="mt-4">No differing columns.</p>
        ) : (
          <div className="overflow-auto">
            <table>
              <thead>
                <tr>
                  {[
                    "Columns",
                    "Record position",
                    "Type",
                    "Reference",
                    "Query",
                    "Evidence",
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {ordered.slice(page * 25, page * 25 + 25).map((d) => (
                  <tr key={d.start}>
                    <td>
                      {d.start === d.end ? d.start : d.start + "–" + d.end}
                    </td>
                    <td>{d.reference_record_position ?? "—"}</td>
                    <td>{d.kind}</td>
                    <td>
                      <code>{d.reference}</code>
                    </td>
                    <td>
                      <code>{d.query}</code>
                    </td>
                    <td>
                      {d.review}
                      {d.consequences.map((c, n) => (
                        <details key={n}>
                          <summary>
                            {c.terms.join(", ")} · {c.impact}
                          </summary>
                          {d.verified_contig} {d.verified_position}
                          <br />
                          {c.raw}
                        </details>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {r.differences.length > 25 && (
          <div className="flex gap-4 items-center my-3">
            <button disabled={!page} onClick={() => go(page - 1)}>
              Previous
            </button>
            Page {page + 1} of {Math.ceil(r.differences.length / 25)}
            <button
              disabled={(page + 1) * 25 >= r.differences.length}
              onClick={() => go(page + 1)}
            >
              Next
            </button>
          </div>
        )}
        <p>{r.interpretation}</p>
      </section>
      <section className="panel p-6">
        <h2>Supporting evidence</h2>
        <p>
          {r.blast.tool} {r.blast.version} · {r.blast.status}
        </p>
        {h && (
          <details>
            <summary>
              Identity {h.pident}% · Query coverage {h.qcovhsp}% · E-value{" "}
              {h.evalue}
            </summary>
            <pre className="alignment">{h.qseq + "\n" + h.sseq}</pre>
          </details>
        )}
        <p>
          SnpEff · {r.annotation.status} {r.annotation.database}{" "}
          {r.annotation.reason}
        </p>
        <details>
          <summary>Run provenance and tool output</summary>
          <p>Alignment SHA-256 · {r.alignment_sha256}</p>
          <pre className="alignment">
            {JSON.stringify(r.provenance, null, 2)}
          </pre>
        </details>
      </section>
    </div>
  );
}
