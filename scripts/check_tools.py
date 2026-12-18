"""Read-only tool inventory. Never load model weights or execute JAR files."""
import os
import re
import shutil
import subprocess
import zipfile
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass


def report(label, version, url):
    status = f"installed ({version})" if version else "missing"
    print(f"{label:19} {status:35} {url}")


def executable(name, flag):
    binary = shutil.which(name)
    if name == "plink2":
        local = ROOT / (os.getenv("PLINK2_BIN") or "tools/plink2/plink2.exe")
        if local.is_file():
            binary = str(local)
    if name == "mafft":
        local = ROOT / (os.getenv("MAFFT_BIN") or "tools/mafft-win/mafft.bat")
        if local.is_file():
            binary = str(local)
    if not binary:
        return None
    try:
        result = subprocess.run([binary, flag], capture_output=True, timeout=6,
                                stdin=subprocess.DEVNULL, errors="replace")
        # Emit only a version token, never arbitrary program output.
        match = re.search(r"\b[vV]?(\d+\.\d+[.\w+-]*)", result.stdout + result.stderr)
        if match:
            return match[1]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "version unknown"


def artifact(variable, default):
    raw = os.getenv(variable) or default
    if not raw:
        return None
    path = ROOT / raw
    if not path.is_file() or not path.stat().st_size:
        return None
    if path.suffix.lower() == ".jar":
        try:
            with zipfile.ZipFile(path) as archive:
                with archive.open("META-INF/MANIFEST.MF") as manifest:
                    match = re.search(rb"Implementation-Version: ([\w.+-]+)", manifest.read(65536))
                    if match:
                        return match[1].decode("ascii")
        except (OSError, KeyError, zipfile.BadZipFile, RuntimeError):
            return "file present, unverified"
    return "file present, version unknown"


def main():
    for label, package, link in [
        ("Biopython", "biopython", "https://biopython.org/download/"),
        ("msprime", "msprime", "https://tskit.dev/msprime/docs/latest/"),
        ("tskit", "tskit", "https://tskit.dev/tskit/docs/stable/installation.html"),
        ("Rasterio", "rasterio", "https://rasterio.readthedocs.io/en/stable/installation.html"),
        ("GDAL Python", "GDAL", "https://gdal.org/en/stable/download.html"),
    ]:
        try:
            version = metadata.version(package)
        except metadata.PackageNotFoundError:
            version = None
        report(label, version, link)
    for label, command, flag, link in [
        ("MAFFT", "mafft", "--version", "https://mafft.ddbj.nig.ac.jp/alignment/software/"),
        ("BLAST+ (blastn)", "blastn", "-version", "https://ftp.ncbi.nlm.nih.gov/blast/executables/blast+/LATEST/"),
        ("VEP", "vep", "--help", "https://github.com/Ensembl/ensembl-vep"),
        ("Cas-OFFinder", "cas-offinder", "--version", "https://github.com/snugel/cas-offinder"),
        ("PLINK 2", "plink2", "--version", "https://www.cog-genomics.org/plink/2.0/"),
        ("SLiM", "slim", "-v", "https://messerlab.org/SLiM/"),
        ("Java", "java", "-version", "https://adoptium.net/"),
        ("GDAL CLI", "gdalinfo", "--version", "https://gdal.org/en/stable/download.html"),
    ]:
        report(label, executable(command, flag), link)
    report("SnpEff", executable("snpEff", "-version") or artifact("SNPEFF_JAR", "tools/snpEff.jar"),
           "https://pcingola.github.io/SnpEff/")
    report("MaxEnt JAR", artifact("MAXENT_JAR", "tools/maxent.jar"),
           "https://biodiversityinformatics.amnh.org/open_source/maxent/")
    model = artifact("AZIMUTH_MODEL", "")
    if not model:
        try:
            package = metadata.distribution("azimuth")
            if any(str(f).endswith(".pickle") and f.locate().is_file() for f in package.files or []):
                model = f"package {package.version}, model unverified"
        except metadata.PackageNotFoundError:
            pass
    report("Azimuth model", model, "https://github.com/MicrosoftResearch/Azimuth")


if __name__ == "__main__":
    main()
