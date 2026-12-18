"""Synthetic test fixtures only. These are not biological observations."""

import gzip
import hashlib
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from . import sources
from .main import create_app

VCF = (
    b"##fileformat=VCFv4.3\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\ttest1\ttest2\n"
    b"fixture\t1\t.\tA\tT\t.\tPASS\t.\tGT:DP\t0/1:8\t1|1:3\n"
)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        c.project = (
            "/api/projects/"
            + c.post("/api/projects", json={"name": "Synthetic test data"}).json()["id"]
        )
        yield c


def upload(client, name, raw):
    return client.post(
        client.project + "/datasets",
        data={
            "source": "Synthetic test fixture",
            "licence": "test",
            "species": "test",
            "assembly": "test",
            "molecule": "DNA",
        },
        files={"file": (name, raw)},
    )


@pytest.mark.parametrize(
    "filename,content,status",
    [
        ("test.fa", b">test\nAGCT\n", "valid"),
        ("test.fasta", b">test\nANR\n", "warning"),
        ("test.fna", b">test\nZZ?\n>test\n", "invalid"),
        ("test.fa", b">\nGC\n", "invalid"),
        ("test.fastq", b"@test\nACT\n+\nIII\n", "valid"),
        ("test.fq", b"@test\nACT\n+\nII\n", "invalid"),
        ("test.vcf", VCF, "valid"),
        ("test.vcf.gz", gzip.compress(VCF), "valid"),
        ("test.vcf.gz", VCF, "invalid"),
        ("test.vcf", VCF.replace(b"1|1", b"1/2"), "invalid"),
        ("test.vcf", VCF.replace(b"\t0/1:8", b""), "invalid"),
        ("test.vcf", VCF.replace(b"test2", b"test1"), "invalid"),
        ("test.vcf", VCF.replace(b"#CHROM", b"#CHR"), "invalid"),
        ("test.csv", b'id,site\ntest,"A,B"\n', "valid"),
        ("test.csv", b"id,site\ntest\n", "invalid"),
        ("test.tsv", b"id\tsite\ntest\tA\n", "valid"),
        ("test.json", b'{"fixture":true}', "valid"),
        ("test.geojson", b'{"type":"Point","coordinates":[0,0]}', "valid"),
        (
            "test.gff3",
            b"##gff-version 3\ntest\t.\tgene\t1\t2\t.\t+\t.\tID=test\n",
            "valid",
        ),
        ("test.gtf", b'test\t.\tgene\t1\t2\t.\t+\t.\tgene_id "test";\n', "valid"),
        ("test.bed", b"test\t0\t1\n", "valid"),
        ("test.bed", b"test\t1\t0\n", "invalid"),
    ],
)
def test_formats(client, filename, content, status):
    response = upload(client, filename, content)
    assert response.status_code == 201, response.text
    data = response.json()
    report = data["attributes"]["qc"]
    assert report["status"] == status, report
    assert (report["readiness"] == "Blocked") == (status == "invalid")
    assert data["sha256"] == hashlib.sha256(content).hexdigest()
    if filename == "test.fasta":
        assert report["summary"]["ambiguous"] == 2
        assert "genotypes" in report["readiness"]
    if filename == "test.vcf" and status == "valid":
        assert report["summary"]["complete_calls"] == 2


def test_lifecycle(client, tmp_path):
    for name in ("test.bcf", "test.shp", "test.exe"):
        assert upload(client, name, b"fixture").status_code == 415
    raw = b">test\nAGCT\n"
    data = upload(client, "test.fa", raw).json()
    path = "/api/datasets/" + data["id"]
    assert client.get(path).json() == data
    assert client.get(path + "/download").content == raw
    assert client.post(path + "/archive").json()["attributes"]["archived_at"]
    assert client.get("/api/datasets").json() == []
    assert client.get("/api/datasets?archived=true").json()[0]["id"] == data["id"]
    assert client.post(path + "/validate").status_code == 409
    assert client.post(path + "/archive?restore=true").status_code == 200
    assert (
        client.post(path + "/validate").json()["attributes"]["qc"]["status"] == "valid"
    )
    next((tmp_path / "files").iterdir()).write_bytes(b"test")
    assert client.get(path + "/download").status_code == 409
    assert (
        client.post(path + "/validate").json()["attributes"]["qc"]["status"]
        == "invalid"
    )


def test_sources(client, monkeypatch):
    def fake(url, params, fasta=False):
        assert url.startswith(sources.GBIF)
        return {
            "endOfRecords": True,
            "results": [
                {"key": 1, "license": "test", "scientificName": "Synthetic fixture"}
            ],
        }

    monkeypatch.setattr(sources, "fetch", fake)
    assert client.get("/api/sources/gbif?q=test").json()["records"][0]["key"] == 1
    result = client.post(
        client.project + "/acquire", json={"provider": "gbif", "q": "test"}
    )
    assert result.status_code == 201
    attrs = result.json()["attributes"]
    assert (
        attrs["licence"] == "test"
        and attrs["retrieved_at"]
        and attrs["query"] == "test"
    )


def test_geo(client, tmp_path):
    import numpy as np
    import pyogrio
    import rasterio
    import shapely

    tif = tmp_path / "test.tif"
    with rasterio.open(
        tif,
        "w",
        driver="GTiff",
        width=2,
        height=2,
        count=1,
        dtype="uint8",
        crs="EPSG:4326",
        transform=rasterio.transform.from_origin(10, 10, 1, 1),
    ) as ds:
        ds.write(np.ones((1, 2, 2), dtype="uint8"))
    assert (
        upload(client, tif.name, tif.read_bytes()).json()["attributes"]["qc"]["status"]
        == "valid"
    )
    for ext, driver in [("gpkg", "GPKG"), ("shp", "ESRI Shapefile")]:
        path = tmp_path / f"test.{ext}"
        pyogrio.raw.write(
            path,
            np.array([shapely.Point(0, 0).wkb], dtype=object),
            [np.array([1])],
            ["test"],
            driver=driver,
            geometry_type="Point",
            crs="EPSG:4326",
        )
        if ext == "shp":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                for suffix in [".shp", ".dbf", ".shx", ".prj"]:
                    z.write(path.with_suffix(suffix), "test" + suffix)
            response = upload(client, "test.zip", buf.getvalue())
        else:
            response = upload(client, path.name, path.read_bytes())
        report = response.json()["attributes"]["qc"]
        assert report["summary"].get("features") == 1, report
