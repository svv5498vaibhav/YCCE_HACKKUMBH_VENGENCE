import { useState } from "react";
type Point = {
  generation: number;
  observed: number;
  low: number;
  high: number;
  expected: number;
  size: number;
  segregating: number;
};
type Trace = {
  observed: number;
  expected: number;
  segregating: number;
  f_is: number | null;
  alt_frequencies: number[];
};
type Pair<T> = { random: T[]; managed: T[] };
export interface Simulation {
  series: Pair<Point>;
  replicate_traces: Pair<Trace>[];
  markers: string[];
  assumptions: string[];
  donor_crosses: number;
  realized_parent_fraction: number;
  excluded_missing: number;
  excluded_by_cap: number;
}
const arms = ["random", "managed"] as const;
const names = { random: "Random mating", managed: "Managed rescue" };
const colors = { random: "#4668ae", managed: "#00836c" };
const pct = (x: number) => (100 * x).toFixed(2) + "%";
export function GenerationChart({
  data,
  parameters,
}: {
  data: Simulation;
  parameters: {
    replicates?: number;
    donor_fraction?: number;
    founders?: string[];
    donors?: string[];
  };
}) {
  const [generation, setGeneration] = useState(data.series.random.length - 1);
  const [rep, setRep] = useState(0);
  const [marker, select] = useState(0);
  const maxG = data.series.random.length - 1;
  const x = (g: number) => 60 + (680 * g) / maxG;
  const peak = Math.max(
    ...arms.flatMap((k) => data.series[k].map((p) => p.high)),
  );
  const upper = Math.max(0.2, Math.ceil(peak * 5) / 5);
  const y = (h: number) => 264 - (236 * h) / upper;
  const delta =
    100 *
    (data.series.managed[generation].observed -
      data.series.random[generation].observed);
  function points(series: Point[], k: "observed" | "high" | "low") {
    return series.map((p) => x(p.generation) + "," + y(p[k])).join(" ");
  }
  return (
    <>
      <p>
        {parameters.replicates} paired replicates · {data.markers.length}{" "}
        markers · {data.donor_crosses} donor crosses per generation (
        {pct(data.realized_parent_fraction)} of parental slots)
      </p>
      <div className="flex gap-4 flex-wrap items-center justify-between mt-6">
        <h2>Observed heterozygosity</h2>
        <div className="flex gap-4">
          {arms.map((k) => (
            <strong key={k} style={{ color: colors[k] }}>
              ● {names[k]}
            </strong>
          ))}
        </div>
      </div>
      <svg
        viewBox="0 0 770 305"
        className="chart"
        role="img"
        aria-label="Mean observed heterozygosity and range across replicates by generation"
      >
        {[0, 0.25, 0.5, 0.75, 1]
          .map((t) => t * upper)
          .map((h) => (
            <g key={h}>
              <text x="50" y={y(h) + 5} textAnchor="end">
                {Math.round(h * 100)}%
              </text>
              <path stroke="#dee8e6" d={"M60 " + y(h) + " H740"} />
            </g>
          ))}
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <text key={i} x={x((i * maxG) / 5)} y="290" textAnchor="middle">
            G{(i * maxG) / 5}
          </text>
        ))}
        {arms.map((k) => (
          <g key={k}>
            <polygon
              fill={colors[k]}
              opacity=".12"
              points={
                points(data.series[k], "high") +
                " " +
                points([...data.series[k]].reverse(), "low")
              }
            />
            <polyline
              fill="none"
              stroke={colors[k]}
              strokeWidth={3}
              strokeDasharray={k === "random" ? "6 3" : undefined}
              points={points(data.series[k], "observed")}
            />
          </g>
        ))}
        <line
          x1={x(generation)}
          x2={x(generation)}
          y1={28}
          y2={264}
          stroke="#5b6c70"
          strokeDasharray="4 4"
        />
        {arms.map((k) => (
          <circle
            key={k}
            cx={x(generation)}
            cy={y(data.series[k][generation].observed)}
            r={5}
            fill={colors[k]}
            stroke="white"
            strokeWidth="2"
          />
        ))}
      </svg>
      <p>
        Lines show means. Shading spans the minimum and maximum across
        replicates. Overlapping curves can hide one another.
      </p>
      <label className="slider">
        Generation {generation} of {maxG}
        <input
          type="range"
          aria-label="Generation"
          min={0}
          max={maxG}
          value={generation}
          onChange={(e) => setGeneration(+e.target.value)}
        />
      </label>
      <div className="origin" aria-live="polite">
        <b>
          G{generation} ·{" "}
          {Math.abs(delta) < 0.005
            ? "No difference to two decimal places"
            : "Managed mean " +
              Math.abs(delta).toFixed(2) +
              " percentage points " +
              (delta < 0 ? "below" : "above") +
              " random mating"}
        </b>
        <p>
          Simulated heterozygosity alone cannot establish a change in fitness.
        </p>
      </div>
      <div className="tableScroll">
        <table>
          <thead>
            <tr>
              <th>Scenario</th>
              <th>Size</th>
              <th>Observed H</th>
              <th>Range</th>
              <th>Expected H</th>
              <th>Mean variable loci</th>
            </tr>
          </thead>
          <tbody>
            {arms.map((k) => {
              const p = data.series[k][generation];
              return (
                <tr key={k}>
                  <td style={{ color: colors[k] }}>{names[k]}</td>
                  <td>{p.size}</td>
                  <td>{pct(p.observed)}</td>
                  <td>
                    {pct(p.low)} – {pct(p.high)}
                  </td>
                  <td>{pct(p.expected)}</td>
                  <td>{p.segregating.toFixed(1)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <details>
        <summary>
          Allele frequencies and F_IS at generation {generation}
        </summary>
        <div className="fields">
          <label>
            Replicate
            <select value={rep} onChange={(e) => setRep(+e.target.value)}>
              {data.replicate_traces.map((_, i) => (
                <option key={i} value={i}>
                  {i + 1}
                </option>
              ))}
            </select>
          </label>
          <label>
            Marker
            <select value={marker} onChange={(e) => select(+e.target.value)}>
              {data.markers.map((m, i) => (
                <option key={m} value={i}>
                  {m}
                </option>
              ))}
            </select>
          </label>
        </div>
        {arms.map((k) => {
          const p = data.replicate_traces[rep][k][generation];
          return (
            <p key={k}>
              <b>{names[k]}</b> · ALT frequency {pct(p.alt_frequencies[marker])}{" "}
              · Panel F_IS {p.f_is?.toFixed(4) ?? "undefined"}
            </p>
          );
        })}
      </details>
      <h2 className="mt-6">Model assumptions</h2>
      <p>Founders · {parameters.founders?.join(", ")}</p>
      <p>
        Donors · {parameters.donors?.join(", ") || "None"} · Requested share{" "}
        {pct(parameters.donor_fraction || 0)}
      </p>
      <p>
        {data.excluded_missing} markers excluded for missing calls and{" "}
        {data.excluded_by_cap} for the demo limit.
      </p>
      <ul className="list-disc pl-5 mt-3 space-y-2">
        {data.assumptions.map((s) => (
          <li key={s}>{s}</li>
        ))}
      </ul>
    </>
  );
}
