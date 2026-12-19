import { useState, useEffect } from "react";
import { Download, FileCheck2, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import { request, base, type Dataset, type Project } from "./api";

interface Report {
  label?: string;
  generated_at: string;
  scope: string;
  dataset: Pick<
    Dataset,
    "id" | "filename" | "sha256" | "source" | "created_at" | "size_bytes"
  > & {
    integrity: "verified" | "mismatch" | "unavailable";
    species: string | null;
    assembly: string | null;
    accession: string | null;
    licence: string | null;
    doi: string | null;
    retrieved_at: string | null;
  };
  qc: {
    status: string;
    summary: {
      records: number | null;
      molecule: string | null;
      total_length: number | null;
      ambiguous: number | null;
      duplicates: number | null;
    };
    checked_at: string | null;
    reference_completeness: string;
  };
  comparisons: {
    id: string;
    tool: string;
    version: string;
    created_at: string;
  }[];
  evidence: { label: string; status: string; reason: string }[];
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
          <Review key={id} id={id} />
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
  const [report, set] = useState<Report>();
  const [error, fail] = useState("");
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let active = true;
    request<Report>(path)
      .then((r) => {
        if (active) set(r);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [path, attempt]);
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
  if (!report) return <p role="status">Checking file integrity…</p>;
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
      {d.integrity !== "verified" && (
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
          <dl>
            {Object.entries({
              "File integrity": d.integrity,
              "Prior QC": report.qc.status,
              "FASTA records": report.qc.summary.records,
              "QC alphabet used": report.qc.summary.molecule,
              "Total sequence length": report.qc.summary.total_length,
              "Ambiguous symbols": report.qc.summary.ambiguous,
              "Duplicate record IDs": report.qc.summary.duplicates,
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
          <small>
            Integrity checked {new Date(report.generated_at).toLocaleString()}
          </small>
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
