"""Single-grid habitat models. All predictions share one complete-case footprint."""

import os
import re
import shutil
import subprocess
import zipfile
from typing import Literal

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pyproj import Geod
from shapely import box

from .config import ROOT
from .sequence_tools import digest

BASELINE = "rule-based/environmental suitability baseline"
UNITS = {
    "temperature": "°C",
    "precipitation": "mm",
    "elevation": "m",
    "landcover": "code",
}
NODATA = -9999


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True, str_min_length=1
    )


class Layer(Input):
    dataset_id: str
    kind: Literal["temperature", "precipitation", "elevation", "landcover"]
    unit: str
    minimum: float
    maximum: float
    weight: float = Field(gt=0, le=10000)
    origin: Literal["hypothetical", "user-defined", "sourced"]
    citation: str | None = None
    future_id: str | None = None

    @model_validator(mode="after")
    def check(self):
        if self.unit != UNITS[self.kind] or self.minimum > self.maximum:
            raise ValueError("Check units and range")
        if self.origin == "sourced" and not self.citation:
            raise ValueError("Cite the range source")
        return self


class Future(Input):
    model: str
    pathway: str
    period: str
    source: str


class Demography(Input):
    initial: int = Field(gt=0, le=10000000)
    capacity: int = Field(gt=0, le=10000000)
    reproduction: float = Field(ge=0, le=20)
    mortality: float = Field(ge=0, le=1)
    years: int = Field(ge=1, le=500)
    replicates: int = Field(ge=1, le=10000)
    seed: int = Field(ge=0)


class Study(Input):
    species: str = Field(max_length=150)
    occurrences: str | None = None
    layers: list[Layer] = Field(min_length=1, max_length=4)
    threshold: float = Field(gt=0, le=1)
    threshold_origin: Literal["hypothetical", "user-defined", "sourced"]
    threshold_source: str | None = None
    future: Future | None = None
    demography: Demography | None = None

    @model_validator(mode="after")
    def check(self):
        kinds = {l.kind for l in self.layers}
        ids = [l.dataset_id for l in self.layers] + [
            l.future_id for l in self.layers if l.future_id
        ]
        if (
            len(set(ids)) != len(ids)
            or "temperature" not in kinds
            or len(kinds) != len(self.layers)
        ):
            raise ValueError("Choose unique layers including temperature")
        if bool(self.future) != any(l.future_id for l in self.layers):
            raise ValueError("Supply future metadata with replacement layers")
        if self.threshold_origin == "sourced" and not self.threshold_source:
            raise ValueError("Cite the threshold")
        if self.demography and self.demography.initial > self.demography.capacity:
            raise ValueError("Initial population exceeds capacity")
        return self


def persistence(d):
    if not d:
        return {"status": "Unavailable without demographic assumptions"}
    rng = np.random.default_rng(d.seed)
    n = np.full(d.replicates, d.initial)
    for _ in range(d.years):
        survivors = rng.binomial(n, 1 - d.mortality)
        n = np.minimum(d.capacity, survivors + rng.poisson(survivors * d.reproduction))
    return {
        "status": "Conditional demographic simulation",
        "model": "Annual binomial survival, Poisson births per survivor, hard capacity cap. No habitat coupling.",
        "persistent_fraction": float((n > 0).mean()),
        "final_quantiles_05_50_95": np.quantile(n, [0.05, 0.5, 0.95]).tolist(),
    }


def detect():
    jar = ROOT / (os.getenv("MAXENT_JAR") or "tools/maxent.jar")
    java = shutil.which("java")
    info = {"java": None, "jar_sha256": None, "reason": None}
    try:
        if java:
            v = subprocess.run(
                [java, "-version"],
                capture_output=True,
                text=True,
                timeout=8,
                check=True,
            )
            info["java"] = (v.stderr or v.stdout).splitlines()[0]
        if jar.is_file():
            with zipfile.ZipFile(jar) as f:
                if "density/MaxEnt.class" in f.namelist():
                    info["jar_sha256"] = digest(jar)
        if not info["java"]:
            info["reason"] = "Java unavailable"
        elif not info["jar_sha256"]:
            info["reason"] = "MaxEnt JAR missing or incompatible"
    except (OSError, zipfile.BadZipFile, subprocess.SubprocessError, IndexError):
        info["reason"] = "Java or MaxEnt archive check failed"
    return info, java, jar


def read_grid(path, l, grid):
    with rasterio.open(path, driver="GTiff") as s:
        t = s.transform
        if (
            s.count != 1
            or s.crs != rasterio.crs.CRS.from_epsg(4326)
            or t.b
            or t.d
            or t.a <= 0
            or abs(t.a + t.e) > 1e-10
            or not np.isfinite(tuple(t)).all()
            or not box(-180.000001, -90.000001, 180.000001, 90.000001).covers(
                box(*s.bounds)
            )
        ):
            raise ValueError(
                "Use one north-up EPSG:4326 band with square cells and valid geographic bounds."
            )
        if s.width * s.height > 3000000:
            raise ValueError("Crop grids to at most 3 million cells before upload.")
        if grid and (
            grid["shape"] != s.shape
            or not grid["transform"].almost_equals(t, precision=1e-9)
        ):
            raise ValueError(
                "Align extent, resolution and pixel origins before modelling."
            )
        grid.update(transform=t, shape=s.shape, bounds=list(s.bounds))
        unit = s.units[0] or s.tags(1).get("units")
        if (
            unit
            and unit.lower()
            not in {
                "°C": ["°c", "c", "degc", "celsius", "degrees celsius"],
                "mm": ["mm"],
                "m": ["m", "metres", "meters"],
                "code": ["code", "class", "1"],
            }[l.unit]
        ):
            raise ValueError(
                f"Conflicting {l.kind} units. Convert to {l.unit} before import."
            )
        a = (
            s.read(1, masked=True, out_dtype="float64").filled(np.nan) * s.scales[0]
            + s.offsets[0]
        )
        a[~np.isfinite(a)] = np.nan
        good = a[np.isfinite(a)]
        if (
            not good.size
            or (good == NODATA).any()
            or (l.kind == "temperature" and (good.min() < -100 or good.max() > 100))
            or (l.kind == "precipitation" and good.min() < 0)
            or (l.kind == "landcover" and np.any(good != np.floor(good)))
        ):
            raise ValueError(f"Check {l.kind} values, declared units and NoData mask.")
        grid.setdefault("metadata", {})[
            l.dataset_id if not grid.get("future") else l.future_id
        ] = {
            "unit_tag": unit,
            "unit": l.unit,
            "nodata": str(s.nodata),
            "missing": int(a.size - good.size),
            "scale": s.scales[0],
            "offset": s.offsets[0],
        }
        return a


def occupied(points, grid, mask):
    df = pd.DataFrame([p for p in points if p["status"] in ("VALID", "WARNING")])
    if df.empty:
        return []
    geo = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.x, df.y), crs=4326)
    geo = geo[geo.intersects(box(*grid["bounds"]))]
    if geo.empty:
        return []
    rows, cols = rasterio.transform.rowcol(
        grid["transform"], geo.geometry.x, geo.geometry.y
    )
    return sorted(
        {
            (int(c), int(r))
            for r, c in zip(rows, cols)
            if 0 <= c < mask.shape[1] and 0 <= r < mask.shape[0] and mask[r, c]
        }
    )


def partition(cells):
    if len(cells) >= 20:
        cut = cells[int(0.8 * len(cells))][0]
        train = [p for p in cells if p[0] < cut]
        test = [p for p in cells if p[0] >= cut]
        if len(train) >= 10 and len(test) >= 4:
            return train, test
    return cells, []


def baseline(values, layers):
    return sum(
        l.weight * ((values[l.kind] >= l.minimum) & (values[l.kind] <= l.maximum))
        for l in layers
    ) / sum(l.weight for l in layers)


def fit(work, scenarios, grid, mask, train, info, java, jar):
    t = grid["transform"]
    h, w = mask.shape
    x, y, _, _ = grid["bounds"]
    for name, values in scenarios.items():
        folder = work / name
        folder.mkdir()
        for k, v in values.items():
            np.savetxt(
                folder / (k + ".asc"),
                np.where(mask, v, NODATA),
                fmt="%.10g",
                comments="",
                header=f"ncols {w}\nnrows {h}\nxllcorner {x}\nyllcorner {y}\ncellsize {t.a}\nNODATA_value {NODATA}",
            )
    pd.DataFrame(
        [("target", *rasterio.transform.xy(t, r, c)) for c, r in train],
        columns=["species", "longitude", "latitude"],
    ).to_csv(work / "samples.csv", index=False)
    out = work / "out"
    out.mkdir()
    args = [
        "environmentallayers=current",
        "samplesfile=samples.csv",
        "outputdirectory=out",
        "projectionlayers=" + ",".join(list(scenarios)[1:]),
        "visible=false",
        "autorun",
        "redoifexists",
        "nowarnings",
        "nopictures",
        "noaskoverwrite",
        "outputformat=cloglog",
        "outputfiletype=asc",
        "threads=1",
    ]
    if "landcover" in scenarios["current"]:
        args.extend(["-t", "landcover"])
    info["arguments"] = args
    result = subprocess.run(
        [java, "-Xmx1024m", "-Djava.awt.headless=true", "-jar", str(jar), *args],
        cwd=work,
        capture_output=True,
        check=False,
        timeout=180,
    )
    info["exit_code"] = result.returncode
    log = (
        (out / "maxent.log").read_text(errors="replace")
        if (out / "maxent.log").exists()
        else ""
    )
    version = re.search(r"MaxEnt\s+version\s+([\w.]+)", log, re.IGNORECASE)
    info["version"] = version.group(1) if version else "see JAR checksum"
    if result.returncode or not (out / "target.lambdas").is_file():
        raise ValueError(
            "MaxEnt did not fit a model. Check variability and occupied cells."
        )
    predictions = {}
    for name in scenarios:
        with rasterio.open(
            out / ("target" + ("" if name == "current" else "_" + name) + ".asc")
        ) as src:
            a = src.read(1, masked=True).filled(np.nan)
            if (
                a.shape != mask.shape
                or not src.transform.almost_equals(t, precision=1e-6)
                or not np.isfinite(a[mask]).all()
                or a[mask].min() < 0
                or a[mask].max() > 1
            ):
                raise ValueError("Invalid MaxEnt projection grid.")
            predictions[name] = a
    with zipfile.ZipFile(work / "model.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in [work / "samples.csv", *out.glob("*")]:
            if f.is_file() and f.suffix in (".log", ".lambdas", ".csv"):
                z.write(f, f.name)
    return predictions


def area_rows(grid):
    geod = Geod(ellps="WGS84")
    t = grid["transform"]
    areas = []
    for row in range(grid["shape"][0]):
        y = t.f + row * t.e
        areas.append(
            abs(
                geod.polygon_area_perimeter([0, t.a, t.a, 0], [y, y, y + t.e, y + t.e])[
                    0
                ]
            )
            / 1e6
        )
    return np.array(areas)


def export(work, name, values, grid, mask):
    a = np.where(mask, values, NODATA).astype("float32")
    with rasterio.open(
        work / (name + ".tif"),
        "w",
        driver="GTiff",
        width=a.shape[1],
        height=a.shape[0],
        count=1,
        dtype="float32",
        nodata=NODATA,
        crs=4326,
        transform=grid["transform"],
        compress="deflate",
    ) as f:
        f.write(a, 1)
        if name.startswith("temperature"):
            f.set_band_unit(1, "°C")
            return
    delta = name == "difference"
    colors = (
        [[182, 68, 35], [250, 246, 230], [19, 102, 161]]
        if delta
        else [[250, 241, 204], [116, 184, 134], [2, 77, 69]]
    )
    scale = [-1, 0, 1] if delta else [0, 0.5, 1]
    img = np.stack(
        [np.interp(a, scale, c) for c in zip(*colors)] + [mask * 255], axis=-1
    )
    Image.fromarray(img.astype("uint8")).save(work / (name + ".png"))


def calculate(spec, paths, points, work):
    grid = {}
    current = {l.kind: read_grid(paths[l.dataset_id], l, grid) for l in spec.layers}
    scenarios = {
        "current": current,
        "stress": {**current, "temperature": current["temperature"] + 2.5},
    }
    if spec.future:
        grid["future"] = True
        scenarios["future"] = {
            **current,
            **{
                l.kind: read_grid(paths[l.future_id], l, grid)
                for l in spec.layers
                if l.future_id
            },
        }
    mask = np.ones(grid["shape"], bool)
    for layers in scenarios.values():
        for a in layers.values():
            mask &= np.isfinite(a)
    if not mask.any():
        raise ValueError("No shared cells with complete environmental data.")
    cells = occupied(points, grid, mask)
    train, test = partition(cells)
    info, java, jar = detect()
    warnings = [
        "GBIF sampling and detection bias may distort results. Missing uncertainty and rounded points are allowed.",
        "Controlled +2.5°C temperature stress test only. Other predictors held fixed. Suitability does not establish occupancy or survival.",
        "Missing unit tags rely on uploader declarations. Check climate period and spatial precision.",
    ]
    omitted = sorted(set(UNITS) - set(current))
    if omitted:
        warnings.append("Excluded predictors: " + ", ".join(omitted))
    if not info["reason"] and len(train) < 2:
        info["reason"] = (
            "Need at least two distinct occupied cells within complete coverage."
        )
    if not info["reason"]:
        try:
            scores = fit(work, scenarios, grid, mask, train, info, java, jar)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            info["reason"] = "MaxEnt failed: " + (
                str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            )
    if info["reason"]:
        engine = BASELINE
        scores = {
            name: baseline(layers, spec.layers) for name, layers in scenarios.items()
        }
        warnings.append(
            "Range rules are species-specific user inputs. Hypothetical settings require independent evidence."
        )
    else:
        engine = "MaxEnt"
        warnings.append(
            "Cloglog model output. Range rules unused. Check extrapolation, clamping and background extent."
        )
    area = area_rows(grid)
    summaries = {}
    for name, a in scores.items():
        suitable = mask & (a >= spec.threshold)
        summaries[name] = {
            "suitable_km2": float(area @ suitable.sum(axis=1)),
            "cells": int(suitable.sum()),
            "mean": float(a[mask].mean()),
        }
        export(work, name, a, grid, mask)
        export(work, "temperature_" + name, scenarios[name]["temperature"], grid, mask)
    export(work, "difference", scores["stress"] - scores["current"], grid, mask)
    validation = {
        "status": "Unavailable. Need ≥20 occupied cells with a separable eastern holdout."
    }
    if test:
        validation = {
            "status": "Eastern holdout presence capture only. No absence data.",
            "held_out": len(test),
            "captured": sum(
                int(scores["current"][r, c] >= spec.threshold) for c, r in test
            ),
            "cells_col_row": test,
        }
    grid["resolution"] = grid.pop("transform").a
    return {
        "engine": engine,
        "maxent": info,
        "warnings": warnings,
        "grid": grid,
        "available_km2": float(area @ mask.sum(axis=1)),
        "total_km2": float(area.sum() * mask.shape[1]),
        "missing_cells": int((~mask).sum()),
        "occupied_cells": len(cells),
        "training_cells": len(train) if engine == "MaxEnt" else 0,
        "scenarios": summaries,
        "validation": validation,
        "demography": persistence(spec.demography),
    }
