"""Invented test fixtures only. No biological observations."""

import hashlib

import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient

from . import habitat as h
from . import occurrences as gb
from .main import create_app


def test_coordinates():
    p = {
        "key": 1,
        "decimalLongitude": 6,
        "decimalLatitude": 45,
        "coordinateUncertaintyInMeters": 20,
        "license": "test",
        "datasetKey": "fixture",
        "datasetDOI": "example",
    }
    rows = gb.classify(
        [
            p,
            p,
            {},
            dict(p, decimalLatitude=-91),
            dict(p, decimalLongitude=0),
            dict(p, decimalLatitude=46, coordinateUncertaintyInMeters=None),
        ]
    )
    assert [r["status"] for r in rows] == [
        "VALID",
        "NEEDS_REVIEW",
        "INVALID",
        "INVALID",
        "NEEDS_REVIEW",
        "WARNING",
    ]
    assert rows[0]["datasetDOI"] == "example"


def raster(path, values, unit="°C", west=4):
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=3,
        height=2,
        dtype="float32",
        crs=4326,
        transform=rasterio.transform.from_origin(west, 46, 1, 1),
        nodata=-9999,
        count=1,
    ) as s:
        s.write(np.array(values, dtype="float32"), 1)
        s.set_band_unit(1, unit)
    return path.read_bytes()


def test_import_and_analysis(tmp_path, monkeypatch):
    offsets = []

    def fetch(url, params):
        if "match" in url:
            return {
                "usage": {"rank": "SPECIES", "status": "ACCEPTED", "key": "1"},
                "diagnostics": {"matchType": "EXACT"},
            }
        i = params["offset"]
        offsets.append(i)
        return {
            "results": [
                {
                    "key": i,
                    "decimalLongitude": 4.5 + i,
                    "decimalLatitude": 45.5,
                    "coordinateUncertaintyInMeters": 100,
                }
            ],
            "endOfRecords": i == 1,
        }

    monkeypatch.setattr(gb.sources, "fetch", fetch)
    monkeypatch.setenv("MAXENT_JAR", str(tmp_path / "absent.jar"))
    monkeypatch.setattr(h, "fit", lambda *args: pytest.fail("Missing jar"))
    with TestClient(create_app(tmp_path / "db")) as c:
        p = c.post("/api/projects", json={"name": "Fixture"}).json()["id"]
        base = "/api/projects/" + p
        snap = c.post(
            base + "/occurrences", json={"species": "Test species", "limit": 2}
        ).json()
        assert offsets == [0, 1] and snap["attributes"]["counts"] == {"VALID": 2}

        def upload(name, a, unit="°C", west=4):
            data = raster(tmp_path / name, a, unit, west)
            d = c.post(
                base + "/datasets",
                files={"file": (name, data)},
                data={"source": "Test fixture"},
            ).json()
            assert d["attributes"]["qc"]["summary"]["bands"] == 1
            assert d["sha256"] == hashlib.sha256(data).hexdigest()
            return d["id"]

        a = [[0, 2, -9999], [3, 4, 5]]
        temp = upload("test.tif", a)
        rain = upload("rain.tif", [[0, 1, 1], [1, 1, 1]], "mm")
        future = upload("later.tif", [[1, 1, 1], [1, 1, 1]])
        layers = [
            {
                "kind": "temperature",
                "unit": "°C",
                "minimum": 0,
                "maximum": 3,
                "weight": 1,
                "dataset_id": temp,
                "origin": "hypothetical",
                "future_id": future,
            },
            {
                "kind": "precipitation",
                "unit": "mm",
                "minimum": 1,
                "maximum": 2,
                "weight": 1,
                "dataset_id": rain,
                "origin": "user-defined",
            },
        ]
        spec = {
            "species": "Test species",
            "occurrences": snap["id"],
            "layers": layers,
            "threshold": 0.75,
            "threshold_origin": "hypothetical",
            "future": {
                "model": "test",
                "period": "test",
                "pathway": "test",
                "source": "test",
            },
        }
        url = "/api/ecology/" + p + "/runs"
        response = c.post(url, json=spec)
        assert response.status_code == 201, response.text
        r = response.json()
        assert r["engine"] == h.BASELINE and r["maxent"]["reason"]
        assert r["occupied_cells"] == 2 and r["missing_cells"] == 1
        assert [
            r["scenarios"][k]["cells"] for k in ("current", "stress", "future")
        ] == [2, 0, 4]
        assert r["available_km2"] < r["total_km2"]
        assert c.get(url).json()[0]["id"] == r["id"]
        for k in ("temperature_stress.tif", "difference.tif"):
            data = c.get("/api/ecology/files/" + r["id"] + "/" + k).content
            assert hashlib.sha256(data).hexdigest() == r["files"][k]
            with rasterio.MemoryFile(data) as f, f.open() as src:
                assert src.nodata == -9999
                assert src.read(1)[0, 2] == -9999
                assert src.read(1)[0, 1] == (
                    4.5 if k.startswith("temperature") else -0.5
                )
        assert (
            c.get("/api/datasets/" + temp + "/download").content
            == (tmp_path / "test.tif").read_bytes()
        )
        for bad in (upload("wrong.tif", a, "K"), upload("shift.tif", a, west=5)):
            layers[0]["dataset_id"] = bad
            assert c.post(url, json=spec).status_code == 422
        dashboard = c.get("/api/projects/" + p + "/report").json()
        assert [j["status"] for j in dashboard["runs"]] == [
            "failed",
            "failed",
            "completed",
        ]
        assert dashboard["runs"][2]["metrics"]["occupied cells"] == 2
        for file in (tmp_path / "db" / "files").iterdir():
            if (
                hashlib.sha256(file.read_bytes()).hexdigest()
                == r["files"]["difference.tif"]
            ):
                file.write_bytes(b"damaged")
        assert (
            c.get("/api/ecology/files/" + r["id"] + "/difference.tif").status_code
            == 409
        )


def test_holdout_persistence():
    train, test = h.partition([(i, 0) for i in range(20)])
    assert len(test) == 4 and max(train) < min(test)
    assert h.partition([(0, i) for i in range(20)])[1] == []
    assert "Unavailable" in h.persistence(None)["status"]
    d = h.Demography(
        initial=5,
        capacity=10,
        reproduction=1,
        mortality=1,
        years=10,
        replicates=20,
        seed=42,
    )
    assert h.persistence(d)["persistent_fraction"] == 0
    assert h.persistence(d) == h.persistence(d)


def test_genuine_projection_if_installed(tmp_path):
    if h.detect()[0]["reason"]:
        pytest.skip("Java or original MaxEnt missing")
    values = np.arange(100).reshape(10, 10)
    grid = {
        "transform": rasterio.transform.from_origin(0, 10, 1, 1),
        "bounds": [0, 0, 10, 10],
    }
    info, java, jar = h.detect()
    current = {"temperature": values, "landcover": values % 2}
    scores = h.fit(
        tmp_path,
        {
            "current": current,
            "stress": {**current, "temperature": values + 2.5},
            "future": current,
        },
        grid,
        values >= 0,
        [(i, i % 4) for i in range(9)],
        info,
        java,
        jar,
    )
    assert info["exit_code"] == 0 and (tmp_path / "model.zip").exists()
    assert not np.array_equal(scores["stress"], scores["current"])
    np.testing.assert_allclose(scores["future"], scores["current"], atol=1e-5)
