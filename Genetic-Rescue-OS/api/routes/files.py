import hashlib
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from api.routes.cases import open_case, owned
from api.schemas.analysis import Receipt, Upload
from api.services.guest import DB, Guest
from api.services.storage import private_path
from shared.contracts import Identifier

router = APIRouter(prefix="/cases", tags=["private inputs"])
EXTENSIONS = {".fa", ".fas", ".fna", ".fasta"}
NOTICE = "Receipt confirms storage only. Scientific validity and record correspondence are unverified."


class PairParser(MultiPartParser):
    finished = False

    def on_end(self):
        self.finished = True
        super().on_end()


async def parse_pair(request, limit):
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "multipart/form-data":
        raise HTTPException(415, "Send multipart/form-data with file fields A and B.")

    async def bounded():
        count = 0
        async for chunk in request.stream():
            count += len(chunk)
            if count > 2 * limit + 16384:
                raise HTTPException(413, "Upload exceeds the size limit.")
            yield chunk

    parser = PairParser(request.headers, bounded(), max_files=2, max_fields=2, max_part_size=512)
    try:
        form = await parser.parse()
    except (MultiPartException, ValueError, KeyError, UnicodeError):
        raise HTTPException(400, "Malformed multipart upload.") from None
    if not parser.finished:
        await form.close()
        raise HTTPException(400, "Incomplete upload.")
    return form


def store_file(upload, role, source, pair_id, case_id, guest, settings, created):
    name = upload.filename or ""
    if (len(name) > 200 or name != name.strip() or any(c in name for c in "/\\:%")
            or ".." in name or not name.isprintable()):
        raise HTTPException(422, f"Invalid filename for {role}.")
    if Path(name).suffix.lower() not in EXTENSIONS:
        raise HTTPException(415, f"{role} must use .fa, .fas, .fna or .fasta.")
    if not isinstance(source, str) or not source.strip() or len(source) > 160 or not source.isprintable():
        raise HTTPException(422, f"Invalid source for {role}.")
    if (upload.size or 0) > settings.max_upload_bytes:
        raise HTTPException(413, f"{role} exceeds {settings.max_upload_bytes} bytes.")
    artifact_id = uuid4().hex
    key = f"uploads/{case_id}/{artifact_id}.fasta"
    path = private_path(settings.storage_dir, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    h, size = hashlib.sha256(), 0
    content = False
    with path.open("xb") as target:
        created.append(path)
        for chunk in iter(lambda: upload.file.read(65536), b""):
            size += len(chunk)
            if size > settings.max_upload_bytes:
                raise HTTPException(413, f"{role} exceeds the file limit.")
            if not chunk.isascii() or b"\0" in chunk:
                raise HTTPException(422, f"{role} must contain plain FASTA text.")
            h.update(chunk)
            target.write(chunk)
    # Only a format check. No sequence interpretation or alignment here.
    with path.open("rb") as raw:
        first = raw.readline(4097)
        header = first.startswith(b">") and bool(first[1:].strip()) and len(first) <= 4096
        for line in raw:
            if line.startswith(b">"):
                raise HTTPException(422, f"Send one record per role ({role}).")
            if line.strip():
                if not line.strip().isalpha():
                    raise HTTPException(422, f"Expected plain sequence letters for {role}.")
                content = True
    if not header or not content:
        raise HTTPException(422, f"{role} needs a FASTA header and non-empty record.")
    return Upload(artifactId=artifact_id, filename=name, role=role, source=source.strip(),
                  sizeBytes=size, sha256=h.hexdigest(), path=key, caseId=case_id,
                  ownerId=guest.ownerId, pairId=pair_id, expiresAt=guest.expiresAt)


def receipts(files):
    return [Receipt.model_validate(item.model_dump(include=set(Receipt.model_fields))) for item in files]


def get_pair(db, guest, case_id, pair_id):
    rows = db.artifacts.find({**owned(guest.ownerId), "caseId": case_id, "pairId": pair_id},
                             {"_id": 0}).sort("role", 1)
    uploads = [Upload.model_validate(row) for row in rows]
    if [file.role for file in uploads] != ["A", "B"]:
        raise HTTPException(404, "Input pair not found.")
    return uploads


def save_pair(form, db, guest, case_id, settings):
    if (len(form.multi_items()) != len(form) or set(form) - {"A", "B", "sourceA", "sourceB"}
            or any(not isinstance(form.get(role), UploadFile) for role in "AB")):
        raise HTTPException(422, "Assign exactly one file each to A and B.")
    pair_id = uuid4().hex
    created = []
    try:
        files = [store_file(form[role], role, form.get("source" + role, "User upload"),
                            pair_id, case_id, guest, settings, created) for role in "AB"]
        db.artifacts.insert_many([item.model_dump() for item in files])
        changed = db.cases.update_one({**owned(guest.ownerId), "caseId": case_id},
                                      {"$set": {"activePairId": pair_id}})
        if not changed.matched_count:
            db.artifacts.delete_many({"ownerId": guest.ownerId, "pairId": pair_id})
            raise HTTPException(404, "Case unavailable.")
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return {"pairId": pair_id, "files": receipts(get_pair(db, guest, case_id, pair_id)), "notice": NOTICE,
            "maxUploadBytes": settings.max_upload_bytes}


@router.post("/{case_id}/files", status_code=201, openapi_extra={
    "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["A", "B"], "additionalProperties": False,
        "properties": {
            "A": {"type": "string", "format": "binary"},
            "B": {"type": "string", "format": "binary"},
            "sourceA": {"type": "string", "maxLength": 160},
            "sourceB": {"type": "string", "maxLength": 160},
        },
    }}}},
})
async def register(case_id: Identifier, request: Request, db: DB, guest: Guest):
    await run_in_threadpool(open_case, case_id, db, guest)
    settings = request.app.state.settings
    form = await parse_pair(request, settings.max_upload_bytes)
    try:
        return await run_in_threadpool(save_pair, form, db, guest, case_id, settings)
    finally:
        await form.close()


@router.get("/{case_id}/files")
def latest(case_id: Identifier, request: Request, db: DB, guest: Guest):
    row = db.cases.find_one({**owned(guest.ownerId), "caseId": case_id}, {"activePairId": 1})
    if not row:
        raise HTTPException(404, "Case not found.")
    pair = row.get("activePairId")
    return {"pairId": pair, "files": receipts(get_pair(db, guest, case_id, pair)) if pair else [],
            "notice": NOTICE, "maxUploadBytes": request.app.state.settings.max_upload_bytes}
