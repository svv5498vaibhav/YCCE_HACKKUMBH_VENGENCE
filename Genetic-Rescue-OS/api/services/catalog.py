"""Local, operator-supplied manifests. No network access or species fallback."""
from pathlib import Path

from pydantic import ValidationError

from api.schemas.analysis import Dataset, Manifest
from api.services.storage import digest, private_path


def inspect_package(root: Path, manifest: Manifest) -> Dataset:
    item = Dataset(**manifest.model_dump(), status="available")
    try:
        path = private_path(root, manifest.file)
        if not path.is_file():
            item.status, item.reason = "missing", "Package file is missing."
        elif path.stat().st_size != item.sizeBytes or digest(path) != item.sha256:
            item.status, item.reason = "incompatible", "File size or SHA-256 does not match."
    except (OSError, ValueError):
        item.status, item.reason = "incompatible", "Package path is unsafe or unreadable."
    return item


def catalog(db, root: Path, case=None):
    directory = private_path(root, "manifests")
    entries: dict[str, Dataset] = {}
    warnings = []
    for file in sorted(directory.glob("*.json")):
        try:
            if file.is_symlink() or file.stat().st_size > 65536:
                raise ValueError()
            manifest = Manifest.model_validate_json(file.read_bytes())
        except (ValidationError, ValueError, OSError):
            warnings.append(f"Invalid manifest: {file.name}")
            continue
        key = manifest.datasetId
        if key in entries:
            entries[key].status = "incompatible"
            entries[key].reason = "Duplicate dataset ID in local manifests."
        else:
            entries[key] = inspect_package(root, manifest)

    for key, item in entries.items():
        # Use BSON strings for calendar dates. Never persist per-case compatibility.
        db.datasets.replace_one({"datasetId": key}, item.model_dump(mode="json"), upsert=True)
    for doc in db.datasets.find({"file": {"$exists": True}}, {"_id": 0}):
        if doc["datasetId"] not in entries:
            item = Dataset.model_validate(doc)
            item.status, item.reason = "missing", "Manifest no longer present."
            entries[item.datasetId] = item

    if not entries:
        warnings.append("No local dataset packages are registered.")
    if case is not None:
        for item in entries.values():
            if item.status != "available":
                continue
            if item.focalSpecies.casefold() != case.focalSpecies.casefold():
                item.status, item.reason = "incompatible", "Focal species does not match."
            elif item.region.casefold() != case.studyArea.casefold():
                item.status, item.reason = "incompatible", "Study area does not match."
    return entries, warnings
