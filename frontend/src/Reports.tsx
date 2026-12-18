import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Plotly from "plotly.js-basic-dist-min";
import { request, base, api, type Project } from "./api";
import "./reports.css";
type Stage = { title: string; slug: string; state: string; count: number };
type Run = {
  id?: string;
  job: string;
  task: string;
  tool: string;
  version: string;
  status: string;
  synthetic: boolean;
  metrics: Record<string, number | string>;
  url?: string;
  warnings: string[];
  limit: string;
  date: string;
  error?: string;
  inputs?: string[];
  parameters?: unknown;
  sha256?: string;
};
type Summary = {
  name: string;
  synthetic: boolean;
  stages: Stage[];
  datasets: {
    id: string;
    filename: string;
    origin: string;
    source: string;
    sha256: string;
    qc: string;
    archived: boolean;
  }[];
  runs: Run[];
};
function Chart({ stages }: { stages: Stage[] }) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const node = el.current!;
    const saved = stages.filter((s) => s.count > 0);
    Plotly.react(
      node,
      [
        {
          type: "bar",
          orientation: "h",
          y: saved.map((s) => s.title),
          x: saved.map((s) => s.count),
          marker: { color: "#08786b" },
        },
      ],
      {
        margin: { l: 165, r: 20, t: 6, b: 30 },
        height: 75 + 45 * saved.length,
        xaxis: { dtick: 1, rangemode: "tozero" },
      },
      { displayModeBar: false, responsive: true },
    );
    return () => {
      Plotly.purge(node);
    };
  }, [stages]);
  return <div ref={el} />;
}
export default function Reports({ projects }: { projects: Project[] }) {
  const [params, setParams] = useSearchParams();
  const project =
    projects.find((p) => p.id === params.get("project")) || projects[0];
  if (!project)
    return <Link to="/projects">Create a project to start a report</Link>;
  return (
    <div className="portfolio">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1>Project dashboard</h1>
        <select
          aria-label="Report project"
          value={project.id}
          onChange={(e) => setParams({ project: e.target.value })}
        >
          {projects.map((p) => (
            <option value={p.id} key={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>
      <Board key={project.id} project={project} />
    </div>
  );
}
function Board({ project }: { project: Project }) {
  const id = project.id;
  const url = "/api/projects/" + id + "/report";
  const [s, set] = useState<Summary>();
  const [error, warn] = useState("");
  useEffect(() => {
    let active = true;
    let timer: number;
    function refresh() {
      request<Summary>(url)
        .then((data) => {
          if (!active) return;
          set(data);
          if (data.runs.some((r) => ["running", "queued"].includes(r.status)))
            timer = window.setTimeout(refresh, 4000);
        })
        .catch((e) => warn(String(e)));
    }
    refresh();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [url]);
  if (error) return <p role="alert">{error}</p>;
  if (!s) return <p role="status">Verifying saved results…</p>;
  const count = s.runs.filter((r) => r.status === "completed").length;
  return (
    <>
      {s.synthetic && (
        <div className="demoFlag">
          DEMO / SYNTHETIC DATA · See individual input labels
        </div>
      )}
      <section className="panel intake">
        <div className="flex justify-between items-center gap-3 flex-wrap">
          <div>
            <h2>{s.name}</h2>
            <p>
              {project.species} · {s.datasets.length} files including archived ·{" "}
              {count} verified analysis reports
            </p>
          </div>
          <a className="primary" href={base + url + "?download=true"}>
            Download project report
          </a>
        </div>
        {count > 0 && (
          <>
            <h3>Verified reports by module</h3>
            <Chart stages={s.stages} />
          </>
        )}
      </section>
      <h2>Workflow</h2>
      <p>
        Open a module to review its inputs and tool requirements. Each stage
        shows its latest job and total verified reports.
      </p>
      <div className="stages">
        {s.stages.map((x) => (
          <Link
            className="panel"
            key={x.title}
            to={
              x.slug === "datasets"
                ? "/projects/" + id
                : "/" + x.slug + "?project=" + id
            }
          >
            <b>{x.title} →</b>
            <p>
              {x.state}
              {x.count ? " · " + x.count + " saved" : ""}
            </p>
          </Link>
        ))}
      </div>
      <details className="panel intake">
        <summary>Input files and provenance · {s.datasets.length}</summary>
        {s.datasets.map((d) => (
          <div key={d.id} className="entry">
            <Link to={"/datasets/" + d.id}>{d.filename}</Link> ·{" "}
            {d.origin === "synthetic" ? "DEMO / SYNTHETIC DATA" : d.origin} · QC{" "}
            {d.qc} {d.archived && "· archived"}
            <p>{d.source}</p>
            <small>SHA-256 {d.sha256}</small>
          </div>
        ))}
      </details>
      <h2>Analysis history</h2>
      {!s.runs.length && <p>No analysis jobs recorded yet.</p>}
      {s.runs.map((r) => (
        <div className="panel intake" key={r.job}>
          {r.synthetic && <div className="demoFlag">DEMO / SYNTHETIC DATA</div>}
          <small>
            {new Date(r.date).toLocaleString()} · {r.status}
          </small>
          <h2>
            {r.task.replaceAll("_", " ")} · {r.tool} {r.version}
          </h2>
          {r.error && <p role="alert">{r.error}</p>}
          <div className="facts">
            {Object.entries(r.metrics).map(([k, v]) => (
              <div key={k}>
                <small>{k.replaceAll("_", " ")}</small>
                <b>
                  {typeof v === "number"
                    ? v.toLocaleString("en", { maximumFractionDigits: 5 })
                    : (v ?? "Unavailable")}
                </b>
              </div>
            ))}
          </div>
          <p>{r.limit}</p>
          {r.url && (
            <>
              <details>
                <summary>
                  Inputs, settings and warnings ({r.warnings.length})
                </summary>
                {r.inputs?.map((i, j) => (
                  <p key={j}>
                    <a href={api.download(i)}>
                      {s.datasets.find((d) => d.id === i)?.filename}
                    </a>
                  </p>
                ))}
                {r.warnings.map((w, i) => (
                  <p key={i}>{w}</p>
                ))}
                <pre>{JSON.stringify(r.parameters, null, 2)}</pre>
                <small>Report SHA-256 {r.sha256}</small>
              </details>
              <a href={base + r.url}>Download result JSON</a>{" "}
              {r.task === "pairwise_mafft" && (
                <Link to={"/genomics/" + r.id + "?project=" + id}>
                  View differences →
                </Link>
              )}
            </>
          )}
        </div>
      ))}
    </>
  );
}
