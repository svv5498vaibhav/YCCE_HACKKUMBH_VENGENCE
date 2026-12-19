import { useState, useEffect, type FormEvent, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Download,
  Play,
  FlaskConical,
  ArrowRight,
  ChartNoAxesCombined,
} from "lucide-react";
import { request, base, type Dataset, type Project } from "./api";
import { GenerationChart, type Simulation } from "./GenerationChart";
import "./population.css";

const url = "/api/population";
type Sample = {
  id: string;
  missing: number;
  missing_rate: number;
  heterozygous?: number;
  homozygous?: number;
  f?: number;
};
type Panel = {
  samples: Sample[];
  eligible: string[];
  variants: number;
  polymorphic: number;
  warnings: string[];
  pca: { id: string; pc1: number; pc2: number }[];
  preview: {
    id: string;
    ref: string;
    alt: string;
    alt_frequency: number;
    missing_rate: number;
  }[];
};
type Counts = {
  heterozygous: number;
  homozygous: number;
  missing: number;
  observed_heterozygosity: number | null;
};
type Child = {
  offspring: Counts;
  parents: Counts[];
  assumptions: string;
  outcomes: {
    locus: string;
    parents: (string | null)[];
    genotype: string | null;
    inherited: (string | null)[];
    probabilities: Record<string, number> | null;
  }[];
};
type Run = {
  id: string;
  status: string;
  created_at: string;
  task: "plink_qc" | "offspring" | "rescue";
  tool: string;
  version: string;
  error: string;
  input: { label: string; sha256: string; origin: string };
  parameters: {
    parents?: string[];
    seed?: number;
    replicates?: number;
    generations?: number;
    donor_fraction?: number;
    founders?: string[];
    donors?: string[];
    size?: number;
    commands: { argv: string[]; exit_code: number }[];
  };
};
type Report = Run & { results: Panel | Child | Simulation };
function qcPanel(report?: Report) {
  if (report?.task !== "plink_qc" || report.status !== "completed") return;
  const p = report.results;
  if (!p || typeof p !== "object" || !("samples" in p)) return;
  if (Array.isArray(p.samples) && p.samples.every(s => s && typeof s.id === "string" &&
      (s.f == null || typeof s.f === "number")) &&
      Array.isArray(p.eligible) && p.eligible.every(id => typeof id === "string") &&
      Array.isArray(p.preview) && p.preview.every(v => v && typeof v.id === "string") &&
      Array.isArray(p.pca) && p.pca.every(s => s && typeof s.id === "string") &&
      Array.isArray(p.warnings) && p.warnings.every(w => typeof w === "string")) return p;
}
type Tools = { plink: string | null; engine: string; version: string };
const getRun = (id: string) => request<Report>(url + "/runs/" + id);
const pc = (x: number | null | undefined) =>
  x == null ? "—" : (100 * x).toFixed(2) + "%";
const names = {
  plink_qc: "PLINK QC",
  offspring: "Offspring",
  rescue: "12-founder rescue",
};

export function Population({
  projects,
  datasets,
  breeding,
}: {
  projects: Project[];
  datasets: Dataset[];
  breeding: boolean;
}) {
  const [files, setFiles] = useState(
    datasets.filter((d) => ["vcf", "vcf.gz", "bcf"].includes(d.format)),
  );
  const [params, setParams] = useSearchParams();
  const selected = params.get("dataset");
  const project =
    files.find((d) => d.id === selected)?.project_id ||
    projects.find((p) => p.id === params.get("project"))?.id ||
    files[0]?.project_id ||
    projects[0]?.id ||
    "";
  const select = (id: string) =>
    setParams({ dataset: id, project }, { replace: true });
  const [tools, setTools] = useState<Tools>();
  const [busy, setBusy] = useState(false);
  const [error, fail] = useState("");
  const options = files.filter((d) => d.project_id === project);
  const file = options.find((d) => d.id === selected) || options[0];
  useEffect(() => {
    request<Tools>(url + "/tools")
      .then(setTools)
      .catch((e) => fail(e.message));
  }, []);
  async function demo() {
    setBusy(true);
    fail("");
    try {
      const d = await request<Dataset>(
        "/api/projects/" + project + "/synthetic-panel",
        { method: "POST" },
      );
      setFiles([d, ...files]);
      select(d.id);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="pop">
      {file?.attributes.origin === "synthetic" && (
        <div className="demoFlag">DEMO / SYNTHETIC DATA</div>
      )}
      <h1>{breeding ? "Breeding & Rescue" : "Population Genetics"}</h1>
      <p>
        {breeding
          ? "Compare Mendelian offspring draws or follow 12 founders across generations."
          : "Inspect individual diploid genotypes with PLINK 2. Reference FASTA files are excluded."}
      </p>
      <section className="panel intake mt-5">
        <div className="flex flex-wrap justify-between gap-3 items-center">
          <h2>Genotype panel</h2>
          <span className={"badge " + (tools?.plink ? "valid" : "warning")}>
            {tools?.plink ||
              (!tools ? "Checking PLINK…" : "PLINK 2 unavailable")}
          </span>
        </div>
        {projects.length ? (
          <>
            <div className="fields">
              <label>
                Project
                <select
                  aria-label="Project"
                  disabled={busy}
                  value={project}
                  onChange={(e) => {
                    setParams({ project: e.target.value }, { replace: true });
                  }}
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Panel
                <select
                  aria-label="Panel"
                  value={file?.id || ""}
                  disabled={!options.length || busy}
                  onChange={(e) => select(e.target.value)}
                >
                  {!options.length && (
                    <option>No VCF or BCF in this project</option>
                  )}
                  {options.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.attributes.origin === "synthetic"
                        ? "[Synthetic] "
                        : ""}
                      {d.filename} · {d.id.slice(0, 6)}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            {file && (
              <div
                className={
                  "origin " +
                  (file.attributes.origin === "synthetic" ? "warning" : "")
                }
              >
                <b>
                  {file.attributes.label ||
                    (file.attributes.origin === "observed"
                      ? "Observed genotypes (declared by uploader)"
                      : "Origin unverified · QC only")}
                </b>
                <p>
                  {file.attributes.species || "Species unspecified"} ·{" "}
                  {file.attributes.assembly || "Assembly unspecified"} ·{" "}
                  <Link to={"/datasets/" + file.id}>File provenance</Link>
                </p>
              </div>
            )}
            <div className="flex flex-wrap gap-5 items-center mt-4">
              <Link to={"/projects/" + project}>Upload VCF or BCF</Link>
              <button disabled={busy} onClick={demo}>
                <FlaskConical />
                Create synthetic demo panel
              </button>
            </div>
          </>
        ) : (
          <Link to="/projects">Create a project first</Link>
        )}
        {error && <p role="alert">{error}</p>}
        {tools && !tools.plink && (
          <p role="alert">
            Set PLINK2_BIN to the installed PLINK 2 executable in .env and
            restart the API.
          </p>
        )}
      </section>
      {file && (
        <Workspace
          key={file.id}
          file={file}
          breeding={breeding}
          tools={tools}
        />
      )}
    </div>
  );
}

function Workspace({
  file,
  breeding,
  tools,
}: {
  file: Dataset;
  breeding: boolean;
  tools?: Tools;
}) {
  const [runs, setRuns] = useState<Run[]>([]);
  const [qc, setQC] = useState<Report>();
  const [report, show] = useState<Report>();
  const [busy, setBusy] = useState("Loading runs…");
  const [error, fail] = useState("");
  const [mode, change] = useState<"offspring" | "rescue">("rescue");
  const prefix = url + "/datasets/" + file.id;
  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const list = await request<Run[]>(prefix + "/runs");
        const good = list.filter((r) => r.status === "completed");
        const last = good.find((r) => r.task === "plink_qc");
        const output = good.find((r) => r.task !== "plink_qc");
        const panel = last ? await getRun(last.id) : undefined;
        const result = breeding && output ? await getRun(output.id) : panel;
        if (active) {
          setRuns(list);
          setQC(panel);
          show(result);
          if (result?.task === "offspring") change("offspring");
        }
      } catch (e) {
        if (active) fail((e as Error).message);
      } finally {
        if (active) setBusy("");
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [prefix, breeding]);
  async function execute(task: Run["task"], body?: object) {
    setBusy("Running " + names[task] + "…");
    fail("");
    try {
      const result = await request<Report>(
        task === "plink_qc"
          ? prefix + "/qc"
          : url + "/runs/" + qc!.id + "/" + task,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
      );
      if (task === "plink_qc") setQC(result);
      show(result);
      setRuns([result, ...runs]);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  async function open(id: string) {
    setBusy("Opening report…");
    fail("");
    try {
      const saved = await getRun(id);
      show(saved);
      if (saved.task !== "plink_qc") change(saved.task);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  const panel = qcPanel(qc);
  const available = runs.filter((r) =>
    breeding ? r.task !== "plink_qc" : r.task === "plink_qc",
  );
  return (
    <>
      <div className="flex items-center gap-4 flex-wrap mb-5">
        {(!breeding || !qc) && (
          <button
            className="primary"
            disabled={!!busy || !tools?.plink}
            onClick={() => execute("plink_qc")}
          >
            <Play />
            Run PLINK QC
          </button>
        )}
        {qc && (
          <Link
            className="inline-flex gap-2 items-center"
            to={
              (breeding ? "/population" : "/breeding") +
              "?dataset=" +
              file.id +
              "&project=" +
              file.project_id
            }
          >
            {breeding ? "Review PLINK QC" : "Breeding & Rescue"}
            <ArrowRight size={16} />
          </Link>
        )}
      </div>
      {!qc && !busy && (
        <p>
          Run QC first. This panel must contain diploid biallelic SNPs on
          numeric autosomes.
        </p>
      )}
      {breeding &&
        panel &&
        (file.attributes.origin === "observed" ||
          file.attributes.origin === "synthetic") && (
          <section className="panel intake">
            <div className="switch tabs w-fit">
              <button
                aria-pressed={mode === "rescue"}
                onClick={() => change("rescue")}
              >
                12-founder rescue
              </button>
              <button
                aria-pressed={mode === "offspring"}
                onClick={() => change("offspring")}
              >
                Individual offspring
              </button>
            </div>
            <p className="mt-4">
              {tools?.engine} · {panel.eligible.length} eligible individuals
            </p>
            <BreedingForm
              mode={mode}
              ids={panel.eligible}
              disabled={!!busy}
              run={(body) => execute(mode, body)}
            />
          </section>
        )}
      {breeding &&
        panel &&
        file.attributes.origin !== "observed" &&
        file.attributes.origin !== "synthetic" && (
          <p role="alert">
            Upload a panel with declared genotype origin to simulate breeding.
          </p>
        )}
      {busy && (
        <p role="status" className="my-4">
          {busy}
        </p>
      )}
      {error && (
        <p role="alert" className="invalid p-4 mb-5 rounded-lg">
          {error}
        </p>
      )}
      {available.length > 0 && (
        <label className="block mb-5">
          Run history
          <select
            disabled={!!busy}
            value={report?.id || ""}
            onChange={(e) => open(e.target.value)}
          >
            {!available.some((r) => r.id === report?.id) && (
              <option value="">Select a saved run</option>
            )}
            {available.map((r) => (
              <option value={r.id} key={r.id}>
                {names[r.task]} · {new Date(r.created_at).toLocaleString()} ·{" "}
                {r.status} · {r.id.slice(0, 6)}
              </option>
            ))}
          </select>
        </label>
      )}
      {report && <Output key={report.id} report={report} />}
    </>
  );
}

function BreedingForm({
  mode,
  ids,
  disabled,
  run,
}: {
  mode: "offspring" | "rescue";
  ids: string[];
  disabled: boolean;
  run: (x: object) => void;
}) {
  const [founders, pick] = useState(ids.slice(0, 12));
  const [donors, donate] = useState(ids.slice(12, 13));
  const [share, setShare] = useState(ids.length > 12 ? 10 : 0);
  const [filter, search] = useState("");
  const rescue = mode === "rescue";
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const n = (k: string) => Number(data.get(k));
    run(
      rescue
        ? {
            founders,
            donors,
            donor_fraction: share / 100,
            size: n("size"),
            generations: n("generations"),
            replicates: n("replicates"),
            seed: n("seed"),
          }
        : { parents: data.getAll("parent"), seed: n("seed") },
    );
  }
  if (ids.length < (rescue ? 12 : 2))
    return (
      <p role="alert">
        {rescue
          ? "Fewer than 12 eligible founders."
          : "Two called individuals are required."}
      </p>
    );
  const valid = founders.length === 12 && (share === 0 || donors.length > 0);
  return (
    <form onSubmit={submit}>
      <fieldset disabled={disabled}>
        {rescue ? (
          <>
            <div className="flex flex-wrap gap-3 items-center mt-4">
              <b>
                {founders.length}/12 founders · {donors.length} donors
              </b>
              <button
                type="button"
                onClick={() => {
                  pick([]);
                  donate([]);
                }}
              >
                Clear selection
              </button>
              <input
                className="filter"
                type="search"
                aria-label="Filter sample IDs"
                placeholder="Filter sample IDs"
                value={filter}
                onChange={(e) => search(e.target.value)}
              />
            </div>
            <div className="people">
              {ids
                .filter((id) => id.toLowerCase().includes(filter.toLowerCase()))
                .map((id) => (
                  <label key={id}>
                    {id}
                    <select
                      aria-label={"Role for " + id}
                      value={
                        founders.includes(id)
                          ? "founder"
                          : donors.includes(id)
                            ? "donor"
                            : ""
                      }
                      onChange={(e) => {
                        pick([
                          ...founders.filter((x) => x !== id),
                          ...(e.target.value === "founder" ? [id] : []),
                        ]);
                        donate([
                          ...donors.filter((x) => x !== id),
                          ...(e.target.value === "donor" ? [id] : []),
                        ]);
                      }}
                    >
                      <option value="">Unused</option>
                      <option
                        disabled={
                          founders.length === 12 && !founders.includes(id)
                        }
                        value="founder"
                      >
                        Founder
                      </option>
                      <option value="donor">Donor</option>
                    </select>
                  </label>
                ))}
            </div>
            <div className="settings">
              <label>
                Individuals after G0
                <input
                  type="number"
                  required
                  min={12}
                  max={250}
                  defaultValue={48}
                  name="size"
                />
              </label>
              <label>
                Generations
                <select name="generations" defaultValue="50">
                  <option>50</option>
                  <option>100</option>
                </select>
              </label>
              <label>
                Replicates
                <input
                  type="number"
                  min={1}
                  max={10}
                  name="replicates"
                  defaultValue={5}
                  required
                />
              </label>
              <label>
                Donor parent slots (%)
                <input
                  type="number"
                  value={share}
                  step="0.1"
                  onChange={(e) => setShare(Number(e.target.value))}
                  min={0}
                  max={50}
                  required
                />
              </label>
            </div>
            <p>
              Both arms start from these 12 individuals. Random mating excludes
              selfing. Managed mating replaces a fraction of parental slots each
              generation with fixed external donors. Set 0% for a paired
              control. Default selections follow file order.
            </p>
            {!valid && (
              <p role="alert">
                Choose exactly 12 founders and a separate donor for positive
                contribution.
              </p>
            )}
          </>
        ) : (
          <div className="fields">
            {[0, 1].map((i) => (
              <label key={i}>
                Parent {i + 1}
                <select
                  aria-label={"Parent " + (i + 1)}
                  name="parent"
                  defaultValue={ids[i]}
                >
                  {ids.map((id) => (
                    <option key={id}>{id}</option>
                  ))}
                </select>
              </label>
            ))}
          </div>
        )}
        <div className="flex flex-wrap items-end gap-4 mt-4">
          <label className="seedEntry">
            Random seed
            <input
              type="number"
              name="seed"
              min={0}
              max={2147483647}
              defaultValue={42}
              required
            />
          </label>
          <button className="primary" disabled={rescue && !valid}>
            <Play />
            {rescue ? "Simulate rescue" : "Draw offspring"}
          </button>
        </div>
      </fieldset>
    </form>
  );
}

function Output({ report: r }: { report: Report }) {
  const root = base + url + "/runs/" + r.id + "/download/";
  if (r.status !== "completed")
    return <p role="alert">{r.error || r.status}</p>;
  const panel = qcPanel(r);
  const p = r.parameters;
  return (
    <section className="panel result">
      <div className="flex justify-between flex-wrap items-center gap-3 mb-4">
        <h2 className="flex gap-2 items-center">
          <ChartNoAxesCombined />
          {names[r.task]} report
        </h2>
        <div className="flex gap-2">
          <a
            className="secondary inline-flex items-center gap-2"
            href={root + "report"}
          >
            <Download size={17} />
            JSON
          </a>
          {r.task === "plink_qc" && (
            <a className="secondary" href={root + "plink"}>
              PLINK files
            </a>
          )}
        </div>
      </div>
      <p>
        Completed ·{" "}
        {r.task === "plink_qc" ? r.version : r.tool + " " + r.version} ·{" "}
        {new Date(r.created_at).toLocaleString()}
      </p>
      <p className="my-3">
        <b>{r.input?.label}</b>
        {r.task !== "plink_qc" && " · Simulated outcomes only · Seed " + p.seed}
      </p>
      {r.task === "plink_qc" ? (
        panel ? <PanelReport p={panel} /> : <p>QC report not available</p>
      ) : r.task === "offspring" ? (
        <ChildReport c={r.results as Child} parents={p.parents!} />
      ) : (
        <GenerationChart data={r.results as Simulation} parameters={p} />
      )}
      <details>
        <summary>Run settings and provenance</summary>
        <pre className="alignment">
          {JSON.stringify(
            { input: r.input, settings: r.parameters, run: r.id },
            null,
            2,
          )}
        </pre>
      </details>
    </section>
  );
}

function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="tableScroll">
      <table>
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

function PanelReport({ p }: { p: Panel }) {
  const [tab, choose] = useState("Samples");
  return (
    <>
      <div className="metrics">
        {[
          ["Samples", p.samples.length],
          ["Eligible", p.eligible.length],
          ["Markers", p.variants],
          ["Polymorphic", p.polymorphic],
        ].map(([k, v]) => (
          <div className="panel" key={k}>
            <small>{k}</small>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <div className="switch tabs w-fit">
        {["Samples", "Variants", "PCA"].map((name) => (
          <button
            key={name}
            aria-pressed={tab === name}
            onClick={() => choose(name)}
          >
            {name}
          </button>
        ))}
      </div>
      {tab === "Samples" ? (
        <>
          <p className="mt-3">
            Missingness covers all markers. PLINK heterozygosity and F exclude
            monomorphic markers.
          </p>
          <Table
            head={[
              "Individual",
              "Missing calls",
              "Missing %",
              "Heterozygous",
              "Homozygous",
              "F estimate",
            ]}
          >
            {p.samples.map((s) => (
              <tr key={s.id}>
                <td>{s.id}</td>
                <td>{s.missing}</td>
                <td>{pc(s.missing_rate)}</td>
                <td>{s.heterozygous ?? "—"}</td>
                <td>{s.homozygous ?? "—"}</td>
                <td>{s.f?.toFixed(4) ?? "—"}</td>
              </tr>
            ))}
          </Table>
        </>
      ) : tab === "Variants" ? (
        <>
          <p className="mt-3">
            First {p.preview.length} markers. Download PLINK files for all
            variants.
          </p>
          <Table
            head={["Position", "REF", "ALT", "ALT frequency", "Missing %"]}
          >
            {p.preview.map((v) => (
              <tr key={v.id}>
                <td>{v.id}</td>
                <td>{v.ref}</td>
                <td>{v.alt}</td>
                <td>{pc(v.alt_frequency)}</td>
                <td>{pc(v.missing_rate)}</td>
              </tr>
            ))}
          </Table>
        </>
      ) : p.pca.length ? (
        <Table head={["Individual", "PC1", "PC2"]}>
          {p.pca.map((s) => (
            <tr key={s.id}>
              <td>{s.id}</td>
              <td>{s.pc1}</td>
              <td>{s.pc2}</td>
            </tr>
          ))}
        </Table>
      ) : (
        <p>PCA unavailable for this panel.</p>
      )}
      <ul className="space-y-1 mt-4">
        {p.warnings.map((w) => (
          <li key={w}>{w}</li>
        ))}
      </ul>
    </>
  );
}

function ChildReport({ c, parents }: { c: Child; parents: string[] }) {
  const [page, set] = useState(0);
  return (
    <>
      <p>{c.assumptions}</p>
      <Table
        head={[
          "Individual",
          "Heterozygous",
          "Homozygous",
          "Missing",
          "Observed H",
        ]}
      >
        {[...c.parents, c.offspring].map((s, i) => (
          <tr key={i}>
            <td>{parents[i] || "Simulated offspring"}</td>
            <td>{s.heterozygous}</td>
            <td>{s.homozygous}</td>
            <td>{s.missing}</td>
            <td>{pc(s.observed_heterozygosity)}</td>
          </tr>
        ))}
      </Table>
      <h2>Inheritance by locus</h2>
      <Table
        head={[
          "Locus",
          "Parents",
          "Theoretical AA / Aa / aa",
          "Alleles inherited",
          "Random draw",
        ]}
      >
        {c.outcomes.slice(page * 50, page * 50 + 50).map((x) => (
          <tr key={x.locus}>
            <td>{x.locus}</td>
            <td>{x.parents.map((v) => v || "?").join(" × ")}</td>
            <td>
              {x.probabilities
                ? ["AA", "Aa", "aa"]
                    .map((k) => pc(x.probabilities![k]))
                    .join(" / ")
                : "Unavailable"}
            </td>
            <td>{x.inherited.map((v) => v || "?").join(" + ")}</td>
            <td>{x.genotype || "Missing"}</td>
          </tr>
        ))}
      </Table>
      {c.outcomes.length > 50 && (
        <div className="flex gap-3">
          <button disabled={!page} onClick={() => set(page - 1)}>
            Previous
          </button>
          Page {page + 1} of {Math.ceil(c.outcomes.length / 50)}
          <button
            disabled={(page + 1) * 50 >= c.outcomes.length}
            onClick={() => set(page + 1)}
          >
            Next
          </button>
        </div>
      )}
    </>
  );
}
