import { useState, useEffect, useRef } from "react";
import { readQC } from "./qc";
import { Link } from "react-router-dom";
import {
  MapContainer,
  ImageOverlay,
  CircleMarker,
  Popup,
  Rectangle,
} from "react-leaflet";
import { CRS, type LatLngBoundsExpression } from "leaflet";
import Plotly from "plotly.js-basic-dist-min";
import { api, base, request, type Dataset, type Project } from "./api";
import "leaflet/dist/leaflet.css";
import "./ecology.css";

type Point = {
  key: string;
  x: number | null;
  y: number | null;
  status: string;
  eventDate: string;
  license: string;
  reasons: string[];
};
type History = {
  id: string;
  engine: string;
  species: string;
  created_at: string;
};
type Report = History & {
  label?: string;
  version?: string;
  parameters: {
    species: string;
    threshold: number;
    threshold_origin: string;
    future?: Record<string, string>;
    demography?: { years: number };
  };
  points: Point[];
  grid: { bounds: number[]; resolution: number };
  available_km2: number;
  total_km2: number;
  missing_cells: number;
  occupied_cells: number;
  training_cells: number;
  maxent: { reason: string | null; version?: string };
  scenarios: Record<string, { suitable_km2: number }>;
  warnings: string[];
  files: Record<string, string>;
  provenance: { inputs: Record<string, { filename: string; source: string }> };
  validation: { status: string; captured?: number; held_out?: number };
  demography: { status: string; persistent_fraction?: number; model?: string };
};
const path = "/api/ecology/";
const files = (id: string) => path + "files/" + id + "/";
const labels: Record<string, string> = {
  current: "Current",
  stress: "+2.5°C",
  difference: "Change",
  future: "Future",
};
const colors: Record<string, string> = {
  VALID: "#2064ca",
  WARNING: "#f6ab32",
  NEEDS_REVIEW: "#ad3558",
};
const km = (n: number) =>
  n.toLocaleString("en", { maximumFractionDigits: 1 }) + " km²";
const kinds = ["temperature", "precipitation", "elevation", "landcover"];
const units = ["°C", "mm", "m", "code"];
const demo = [
  "initial",
  "capacity",
  "reproduction",
  "mortality",
  "years",
  "replicates",
  "seed",
];
const post = (body: unknown) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

function MapView({ points, r }: { points: Point[]; r?: Report }) {
  const [mode, set] = useState("current");
  const [visible, show] = useState(true);
  const valid = points.filter((p) => p.x != null && p.y != null);
  const [w, s, e, n] = r?.grid.bounds || [-180, -90, 180, 90];
  const bounds: LatLngBoundsExpression =
    r || !valid.length
      ? [
          [s, w],
          [n, e],
        ]
      : valid.map((p) => [p.y!, p.x!]);
  return (
    <>
      <div className="ecoTabs">
        {r &&
          [...Object.keys(r.scenarios), "difference"].map((k) => (
            <button
              type="button"
              key={k}
              aria-pressed={mode === k}
              onClick={() => set(k)}
            >
              {labels[k]}
            </button>
          ))}
        {valid.length > 0 && (
          <button
            type="button"
            onClick={() => show(!visible)}
            aria-pressed={visible}
          >
            GBIF points
          </button>
        )}
      </div>
      <MapContainer
        crs={CRS.EPSG4326}
        bounds={bounds}
        boundsOptions={{ padding: [10, 10], maxZoom: 10 }}
        zoomSnap={0.1}
        scrollWheelZoom={false}
        maxZoom={16}
        minZoom={-2}
        style={{ height: 360 }}
      >
        {r && (
          <>
            <Rectangle
              bounds={bounds}
              pathOptions={{ fill: false, color: "#57817e", weight: 1 }}
            />
            <ImageOverlay
              bounds={bounds}
              url={base + files(r.id) + mode + ".png"}
            />
          </>
        )}
        {visible &&
          valid.map((p, i) => (
            <CircleMarker
              key={i}
              center={[p.y!, p.x!]}
              radius={4}
              pathOptions={{
                weight: 1,
                color: "#fff",
                fillOpacity: 0.85,
                fillColor: colors[p.status],
              }}
            >
              <Popup>
                <a href={"https://www.gbif.org/occurrence/" + p.key}>
                  GBIF {p.key}
                </a>
                <br />
                {p.status} · {p.reasons.join(", ")}
                <br />
                {p.eventDate} · {p.y}, {p.x}
                <br />
                {p.license}
              </Popup>
            </CircleMarker>
          ))}
      </MapContainer>
      {r && (
        <>
          <div className="ecoLegend">
            {mode === "difference" ? "−1 loss" : "0 low"}
            <i className={mode === "difference" ? "delta" : ""} />
            {mode === "difference" ? "+1 gain" : "1 high"}
          </div>
          <small>
            WGS84 · {w.toFixed(2)}° to {e.toFixed(2)}° longitude ·{" "}
            {s.toFixed(2)}° to {n.toFixed(2)}° latitude ·{" "}
            {r.grid.resolution.toFixed(4)}° cells · Grey outside coverage
          </small>
        </>
      )}
      {points.length > 0 && (
        <div className="ecoTabs">
          {[...Object.keys(colors), "INVALID"].map((k) => (
            <small key={k}>
              <b style={{ color: colors[k] }}>●</b>{" "}
              {points.filter((p) => p.status === k).length}{" "}
              {k.replace("_", " ").toLowerCase()}
            </small>
          ))}
        </div>
      )}
    </>
  );
}
function Output({ r }: { r: Report }) {
  const chart = useRef<HTMLDivElement>(null);
  const sc = r.scenarios;
  useEffect(() => {
    const el = chart.current!;
    Plotly.react(
      el,
      [
        {
          type: "bar",
          x: Object.keys(sc).map((k) => labels[k]),
          y: Object.values(sc).map((v) => v.suitable_km2),
          marker: { color: ["#0a7464", "#d48344", "#486eac"] },
        },
      ],
      {
        height: 220,
        margin: { t: 15, l: 72, r: 12, b: 38 },
        yaxis: { rangemode: "tozero" },
        bargap: 0.45,
      },
      { displayModeBar: false, responsive: true },
    );
    return () => {
      Plotly.purge(el);
    };
  }, [sc]);
  return (
    <article className="panel intake">
      {r.label && <div className="demoFlag">{r.label}</div>}
      <small>
        Completed · {r.engine} {r.version || r.maxent.version} ·{" "}
        {new Date(r.created_at).toLocaleString()}
      </small>
      <h2>{r.parameters.species} · Habitat suitability</h2>
      {r.maxent.reason && (
        <p className="ecoAlert">MaxEnt unavailable. {r.maxent.reason}</p>
      )}
      <div className="ecoResults">
        <div>
          <MapView r={r} points={r.points} />
        </div>
        <div>
          <b>Suitable area in km²</b>
          <p>
            {r.parameters.threshold_origin} threshold ≥ {r.parameters.threshold}
          </p>
          <div ref={chart} />
          {Object.entries(sc).map(([k, v]) => (
            <p className="ecoRow" key={k}>
              {labels[k]} <strong>{km(v.suitable_km2)}</strong>
            </p>
          ))}
          <p className="ecoRow">
            Stress change{" "}
            <strong>
              {km(sc.stress.suitable_km2 - sc.current.suitable_km2)}
            </strong>
          </p>
          <p>
            Coverage {km(r.available_km2)} of {km(r.total_km2)} ·{" "}
            {r.missing_cells} missing cells
          </p>
        </div>
      </div>
      {r.parameters.future && (
        <p>
          Future scenario · {Object.values(r.parameters.future).join(" · ")}
        </p>
      )}
      <p>
        <b>
          {r.occupied_cells} occupied cells · {r.training_cells} training cells
        </b>{" "}
        ·{" "}
        {r.validation.held_out &&
          r.validation.captured +
            " of " +
            r.validation.held_out +
            " held-out cells captured. "}
        {r.validation.status}
      </p>
      <p>
        Persistence · {r.demography.status}{" "}
        {r.demography.persistent_fraction != null && (
          <>
            {(100 * r.demography.persistent_fraction).toFixed(1)}% persisted
            through {r.parameters.demography?.years} years. {r.demography.model}
          </>
        )}
      </p>
      {r.warnings.map((w) => (
        <p key={w}>• {w}</p>
      ))}
      <details>
        <summary>Data sources and model inputs</summary>
        {Object.values(r.provenance.inputs).map((d) => (
          <p key={d.filename}>
            {d.filename} · {d.source}
          </p>
        ))}
        <pre>{JSON.stringify(r.parameters, null, 2)}</pre>
      </details>
      <div className="ecoTabs">
        {[
          "report.json",
          ...Object.keys(r.files).filter((k) => !k.endsWith(".png")),
        ].map((k) => (
          <a key={k} href={base + files(r.id) + k}>
            {k}
          </a>
        ))}
      </div>
    </article>
  );
}

function Workspace({
  project,
  rows,
  add,
}: {
  project: Project;
  rows: Dataset[];
  add: (d: Dataset) => void;
}) {
  const datasets = rows;
  const [inspect, open] = useState(false);
  const [species, rename] = useState(project.species);
  const [snapshot, choose] = useState(
    rows.find(
      (r) =>
        r.attributes.kind === "presence_snapshot" &&
        r.attributes.species === project.species,
    )?.id || "",
  );
  const [points, plot] = useState<Point[]>([]);
  const [history, list] = useState<History[]>([]);
  const [report, set] = useState<Report>();
  const [busy, wait] = useState("");
  const [error, warn] = useState("");
  const [future, compare] = useState(false);
  const [population, simulate] = useState(false);
  const [tools, status] = useState("Checking Java and MaxEnt…");
  const [layers, select] = useState<Record<string, string>>({});
  const url = path + project.id + "/runs";
  const rasters = datasets.filter(
    (d) => d.format === "geotiff" && readQC(d.attributes?.qc).status !== "invalid",
  );
  const choices = rasters.map((d) => (
    <option key={d.id} value={d.id}>
      {d.filename} · {d.id.slice(0, 6)}
    </option>
  ));
  async function run(message: string, fn: () => Promise<void>) {
    wait(message);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn(String(e));
    } finally {
      wait("");
    }
  }
  async function load(id: string) {
    set(await request<Report>(files(id) + "report.json"));
  }
  useEffect(() => {
    void run("Loading saved runs…", async () => {
      const h = await request<History[]>(url);
      list(h);
      if (h.length) await load(h[0].id);
      const t = await request<{ reason: string | null; java: string }>(
        path + "tools",
      );
      status(t.reason || "MaxEnt JAR detected · " + t.java);
    });
  }, [url]);
  useEffect(() => {
    let active = true;
    plot([]);
    if (snapshot)
      request<{ points: Point[] }>("/api/datasets/" + snapshot + "/download")
        .then((x) => {
          if (active) plot(x.points);
        })
        .catch((e) => warn(String(e)));
    return () => {
      active = false;
    };
  }, [snapshot]);
  return (
    <>
      {history.length > 0 && (
        <label>
          Saved analyses
          <select
            disabled={!!busy}
            value={report?.id || ""}
            onChange={(e) =>
              void run("Opening run…", () => load(e.target.value))
            }
          >
            {history.map((h) => (
              <option key={h.id} value={h.id}>
                {h.species} · {h.engine} ·{" "}
                {new Date(h.created_at).toLocaleString()}
              </option>
            ))}
          </select>
        </label>
      )}
      {report && <Output key={report.id} r={report} />}
      <section className="panel intake">
        <h2>1 · Species and occurrences</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            void run(
              "Resolving species and retrieving GBIF records…",
              async () => {
                const row = await request<Dataset>(
                  "/api/projects/" + project.id + "/occurrences",
                  post({ species, limit: Number(f.get("limit")) }),
                );
                add(row);
                choose(row.id);
              },
            );
          }}
        >
          <div className="fields">
            <label>
              Scientific name
              <input
                value={species}
                required
                onChange={(e) => {
                  rename(e.target.value);
                  choose("");
                }}
              />
            </label>
            <label>
              Maximum records
              <input
                type="number"
                name="limit"
                min="1"
                max="1000"
                defaultValue="300"
              />
            </label>
          </div>
          <button className="secondary" disabled={!!busy}>
            Retrieve GBIF records
          </button>
        </form>
        <label>
          Occurrence snapshot
          <select value={snapshot} onChange={(e) => choose(e.target.value)}>
            <option value="">No occurrences · use range rules</option>
            {datasets
              .filter(
                (d) =>
                  d.attributes.kind === "presence_snapshot" &&
                  d.attributes.species?.toLowerCase() ===
                    species.trim().toLowerCase(),
              )
              .map((d) => (
                <option key={d.id} value={d.id}>
                  {d.filename} · {new Date(d.created_at).toLocaleString()}
                </option>
              ))}
          </select>
        </label>
        {snapshot && (
          <a href={api.download(snapshot)}>
            Download records and coordinate QC
          </a>
        )}
        {points.length > 0 && (
          <details onToggle={(e) => open(e.currentTarget.open)}>
            <summary>Inspect {points.length} GBIF records and QC</summary>
            {inspect && <MapView key={snapshot} points={points} />}
          </details>
        )}
        <p>
          Only valid and warning points enter modelling. Review flagged records
          and sampling bias before interpreting results.
        </p>
      </section>
      <section className="panel intake">
        <h2>2 · Environmental grids</h2>
        <p>
          Select matching resolution BIO1, BIO12 or elevation from{" "}
          <a href="https://www.worldclim.org/data/worldclim21.html">
            WorldClim 2.1
          </a>
          . Extract the TIFFs and crop to the same study extent. Use
          single-band, square WGS84 cells, up to 3 million per grid. Confirm
          physical units below. <Link to="/datasets">Open Datasets & QC</Link>
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const el = e.currentTarget;
            void run("Uploading grid…", async () => {
              const d = await api.upload(project.id, f, (p) =>
                wait("Uploading " + p + "%"),
              );
              add(d);
              const qc = readQC(d.attributes?.qc);
              if (qc.status === "invalid")
                throw Error(qc.errors.join(" ") || "Raster validation failed.");
              el.reset();
            });
          }}
        >
          <div className="fields">
            <label>
              GeoTIFF
              <input type="file" name="file" accept=".tif,.tiff" required />
            </label>
            <label>
              Grid origin
              <select name="origin">
                <option value="unverified">User supplied</option>
                <option value="synthetic">DEMO / SYNTHETIC DATA</option>
              </select>
            </label>
            <label>
              Source and preparation
              <input
                name="source"
                required
                placeholder="URL, period, grid and crop"
              />
            </label>
          </div>
          <button className="secondary" disabled={!!busy}>
            Upload grid
          </button>
        </form>
      </section>
      <form
        className="panel intake"
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          const get = (k: string) => f.get(k) || undefined;
          void run("Recalculating habitat scenarios…", async () => {
            const payload = {
              species,
              occurrences: snapshot || undefined,
              layers: kinds.flatMap((k, i) =>
                layers[k]
                  ? [
                      {
                        kind: k,
                        unit: units[i],
                        dataset_id: layers[k],
                        minimum: Number(get(k + "min")),
                        maximum: Number(get(k + "max")),
                        weight: Number(get(k + "weight")),
                        origin: get(k + "origin"),
                        citation: get(k + "cite"),
                        future_id: get(k + "next"),
                      },
                    ]
                  : [],
              ),
              threshold: Number(get("threshold")),
              threshold_origin: get("origin"),
              threshold_source: get("cite"),
              future: future
                ? Object.fromEntries(
                    ["model", "period", "pathway", "source"].map((k) => [
                      k,
                      get(k),
                    ]),
                  )
                : undefined,
              demography: population
                ? Object.fromEntries(demo.map((k) => [k, Number(get(k))]))
                : undefined,
            };
            const result = await request<Report>(url, post(payload));
            set(result);
            list([{ ...result, species }, ...history]);
            window.scrollTo(0, 0);
          });
        }}
      >
        <h2>3 · Controlled +2.5°C stress test</h2>
        <p>
          {tools}. Eligible runs use MaxEnt automatically. Enter
          species-specific fallback ranges in case fitting is unavailable. The
          rule score is the fraction of weight within inclusive ranges.
        </p>
        <label>
          <input
            type="checkbox"
            checked={future}
            onChange={(e) => compare(e.target.checked)}
          />{" "}
          Also compare separate future layers
        </label>
        {future && (
          <>
            <p>Replace at least one grid. Unselected layers stay fixed.</p>
            <div className="fields">
              {["model", "pathway", "period", "source"].map((k) => (
                <label key={k}>
                  Future {k}
                  <input name={k} required />
                </label>
              ))}
            </div>
          </>
        )}
        {kinds.map((k, i) => (
          <fieldset key={k}>
            <label>
              {k} ({units[i]}) {i === 0 ? "· required" : "· optional"}
              <select
                required={!i}
                value={layers[k] || ""}
                onChange={(e) => select({ ...layers, [k]: e.target.value })}
              >
                <option value="">Select grid</option>
                {choices}
              </select>
            </label>
            {layers[k] && (
              <>
                {future && (
                  <label>
                    Future {k}
                    <select name={k + "next"}>
                      <option value="">Keep current</option>
                      {choices}
                    </select>
                  </label>
                )}
                <div className="ecoRules">
                  {["min", "max", "weight"].map((n) => (
                    <label key={n}>
                      {n}
                      <input
                        name={k + n}
                        type="number"
                        step="any"
                        required
                        min={n === "weight" ? 0.0001 : undefined}
                        defaultValue={n === "weight" ? 1 : undefined}
                      />
                    </label>
                  ))}
                  <Origin prefix={k} />
                </div>
              </>
            )}
          </fieldset>
        ))}
        <div className="ecoRules">
          <label>
            Threshold
            <input
              type="number"
              name="threshold"
              required
              min=".0001"
              max="1"
              step="any"
              defaultValue=".5"
            />
          </label>
          <Origin prefix="" />
        </div>
        <label>
          <input
            type="checkbox"
            checked={population}
            onChange={(e) => simulate(e.target.checked)}
          />{" "}
          Add independent demographic simulation
        </label>
        {population && (
          <>
            <p>
              Binomial annual mortality followed by Poisson births per survivor,
              capped at carrying capacity. No habitat coupling.
            </p>
            <div className="fields">
              {demo.map((k) => (
                <label key={k}>
                  {k}
                  <input
                    name={k}
                    type="number"
                    min={
                      ["seed", "mortality", "reproduction"].includes(k) ? 0 : 1
                    }
                    max={k === "mortality" ? 1 : undefined}
                    step={["mortality", "reproduction"].includes(k) ? "any" : 1}
                    required
                  />
                </label>
              ))}
            </div>
          </>
        )}
        <button
          className="primary"
          disabled={!!busy || !species.trim() || !rasters.length}
        >
          Run habitat analysis
        </button>
      </form>
      {(busy || error) && (
        <div className="ecoAlert" role="status">
          {busy || error}
        </div>
      )}
    </>
  );
}
function Origin({ prefix }: { prefix: string }) {
  const [value, set] = useState("hypothetical");
  return (
    <>
      <label>
        Evidence
        <select
          name={prefix + "origin"}
          value={value}
          onChange={(e) => set(e.target.value)}
        >
          {["hypothetical", "user-defined", "sourced"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </label>
      {value === "sourced" && (
        <label>
          Citation
          <input required name={prefix + "cite"} />
        </label>
      )}
    </>
  );
}
export default function Ecology({
  projects,
  datasets: initial,
}: {
  projects: Project[];
  datasets: Dataset[];
}) {
  const [datasets, update] = useState(initial);
  const [id, choose] = useState(
    projects.find((p) =>
      datasets.some((d) => d.project_id === p.id && d.format === "geotiff"),
    )?.id || projects[0]?.id,
  );
  const project = projects.find((p) => p.id === id);
  return (
    <div className="eco">
      <h1>Ecology & Climate</h1>
      {project ? (
        <>
          <label>
            Project
            <select value={id} onChange={(e) => choose(e.target.value)}>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <Workspace
            add={(d) => update((old) => [d, ...old])}
            key={id}
            project={project}
            rows={datasets.filter((d) => d.project_id === id)}
          />
        </>
      ) : (
        <Link to="/projects">Create a project to begin</Link>
      )}
    </div>
  );
}
