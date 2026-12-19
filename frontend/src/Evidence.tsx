import { Component, useState, useEffect, type ReactNode } from "react";
import { Download, FileCheck2, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import { request, base, type Dataset, type Project } from "./api";

import { isObject, readQC, text } from "./qc";

function readReport(value: unknown, id: string) {
  if (value == null) return null;
  if (!isObject(value) || !isObject(value.dataset) || value.dataset.id !== id)
    throw Error("The API returned an invalid dataset report.");
  const d = value.dataset;
  function rows<K extends string>(items: unknown, keys: K[]): Record<K, string>[] {
    if (items == null) return [];
    if (!Array.isArray(items) || !items.every(item =>
      isObject(item) && keys.every(key => typeof item[key] === "string")))
      throw Error("The API returned invalid provenance entries.");
    return items;
  }
  return {
    dataset: {
      integrity: text(d.integrity), species: text(d.species), assembly: text(d.assembly),
      source: text(d.source), accession: text(d.accession), doi: text(d.doi),
      licence: text(d.licence), sha256: text(d.sha256),
    },
    label: text(value.label), scope: text(value.scope), generated_at: text(value.generated_at),
    qc: readQC(value.qc),
    comparisons: rows(value.comparisons, ["id", "tool", "version", "created_at"]),
    evidence: rows(value.evidence, ["label", "status", "reason"]),
  };
}

class ReviewBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (this.state.failed) return <div role="alert">
      Unable to display this dataset report.{" "}
      <button onClick={() => this.setState({ failed: false })}>Retry</button>
    </div>;
    return this.props.children;
  }
}

export function Evidence({
  projects,
  datasets,
}: {
  projects: Project[];
  datasets: Dataset[];
}) {
  const files = datasets.filter((d) => d.format === "fasta");
  const [project, choose] = useState(
    files[0]?.project_id || projects[0]?.id || "",
  );
  const [selected, set] = useState("");
  const options = files.filter((f) => f.project_id === project);
  const id = selected || options[0]?.id;
  return (
    <>
      <h1>CRISPR</h1>
      <p>
        Review FASTA provenance and prior quality checks. This page does not run
        editing analyses.
      </p>
      <section className="panel intake mt-6">
        <div className="fields">
          <label>
            Project
            <select
              aria-label="Project"
              value={project}
              disabled={!projects.length}
              onChange={(e) => {
                choose(e.target.value);
                set("");
              }}
            >
              {!projects.length && <option>No projects</option>}
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            FASTA dataset
            <select
              aria-label="FASTA dataset"
              value={id || ""}
              disabled={!id}
              onChange={(e) => set(e.target.value)}
            >
              {!id && <option>No active FASTA files</option>}
              {options.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.filename} · {d.id.slice(0, 6)}
                </option>
              ))}
            </select>
          </label>
        </div>
        {id ? (
          <ReviewBoundary key={id}><Review id={id} /></ReviewBoundary>
        ) : (
          <Link to={project ? "/datasets" : "/projects"}>
            {project ? "Open Datasets & QC" : "Open Projects"}
          </Link>
        )}
      </section>
    </>
  );
}

function Review({ id }: { id: string }) {
  const path = "/api/crispr/datasets/" + encodeURIComponent(id) + "/report";
  const [report, set] = useState<ReturnType<typeof readReport>>();
  const [error, fail] = useState("");
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let active = true;
    request<unknown>(path)
      .then((r) => {
        if (active) set(readReport(r, id));
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [path, id, attempt]);
  if (error)
    return (
      <div role="alert">
        {error}{" "}
        <button
          onClick={() => {
            fail("");
            retry(attempt + 1);
          }}
        >
          Retry
        </button>
      </div>
    );
  if (report === undefined) return <p role="status">Checking file integrity…</p>;
  if (report === null) return <p>QC report not available</p>;
  const d = report.dataset;
  return (
    <>
      {report.label && <div className="demoFlag">{report.label}</div>}
      <div className="flex flex-wrap gap-4 justify-between items-center mb-5">
        <h2 className="flex items-center gap-2">
          <FileCheck2 size={20} />
          Dataset provenance
        </h2>
        <a
          className="secondary inline-flex items-center gap-2"
          href={base + path + "?download=true"}
        >
          <Download size={17} />
          Download JSON
        </a>
      </div>
      {["mismatch", "unavailable"].includes(d.integrity ?? "") && (
        <p className="invalid p-4 rounded-lg mb-4" role="alert">
          {d.integrity === "mismatch"
            ? "The file no longer matches its recorded checksum."
            : "The stored file could not be read."}{" "}
          Prior QC may be out of date.
        </p>
      )}
      <div className="quality">
        <section className="panel p-5">
          <Link
            className="inline-flex items-center gap-1"
            to={"/datasets/" + id}
          >
            Open dataset <ArrowUpRight size={15} />
          </Link>
          {report.qc.message && <p role="status">{report.qc.message}</p>}
          <dl>
            {Object.entries({
              "File integrity": d.integrity,
              "Prior QC": report.qc.status,
              ...(Object.keys(report.qc.summary).length > 0 && {
                "FASTA records": report.qc.summary.records,
                "QC alphabet used": report.qc.summary.molecule,
                "Total sequence length": report.qc.summary.total_length,
                "Ambiguous symbols": report.qc.summary.ambiguous,
                "Duplicate record IDs": report.qc.summary.duplicates,
              }),
              "Reference completeness": report.qc.reference_completeness,
              Species: d.species,
              Assembly: d.assembly,
              Source: d.source,
              Accession: d.accession,
              DOI: d.doi,
              Licence: d.licence,
              "Recorded SHA-256": d.sha256,
            }).map(([key, value]) => (
              <div key={key}>
                <dt>{key}</dt>
                <dd>{value ?? "Unspecified"}</dd>
              </div>
            ))}
          </dl>
          {report.generated_at && <small>
            Integrity checked {new Date(report.generated_at).toLocaleString()}
          </small>}
        </section>
        <section className="panel p-5">
          <h2>Analysis status</h2>
          {report.evidence.map((item) => (
            <div className="border-b border-gray-100 py-4" key={item.label}>
              <div className="flex flex-wrap items-center gap-2 justify-between mb-2">
                <strong>{item.label}</strong>
                <span className="badge">{item.status}</span>
              </div>
              <p>{item.reason}</p>
            </div>
          ))}
          <p className="mt-4">{report.scope}</p>
          <h2 className="mt-6 mb-2">Comparison history</h2>
          {!report.comparisons.length && (
            <p>No matching runs for this dataset and checksum.</p>
          )}
          {report.comparisons.map((run) => (
            <Link
              key={run.id}
              className="block py-2"
              to={"/genomics/" + run.id}
            >
              {run.tool} {run.version} ·{" "}
              {new Date(run.created_at).toLocaleString()} ↗
            </Link>
          ))}
        </section>
      </div>
    </>
  );
}
