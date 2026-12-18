from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pymongo import ReturnDocument

from api.schemas.cases import Case, CaseFields, CaseView
from api.services.guest import DB, Guest
from shared.contracts import Identifier

router = APIRouter(prefix="/cases", tags=["cases"])
PUBLIC = {key: 1 for key in CaseView.model_fields} | {"_id": 0}


def owned(owner_id: str) -> dict:
    return {"ownerId": owner_id, "expiresAt": {"$gt": datetime.now(UTC)}}


def found(row: dict | None) -> CaseView:
    if row is None:
        raise HTTPException(404, "Case not found.")
    return CaseView.model_validate(row)


@router.post("", status_code=201)
def create(fields: CaseFields, db: DB, guest: Guest) -> CaseView:
    case = Case(**fields.model_dump(), caseId=uuid4().hex, ownerId=guest.ownerId,
                expiresAt=guest.expiresAt, updatedAt=datetime.now(UTC))
    db.cases.insert_one(case.model_dump())
    return found(case.model_dump(include=set(CaseView.model_fields)))


@router.get("")
def listing(db: DB, guest: Guest) -> list[CaseView]:
    rows = db.cases.find(owned(guest.ownerId), PUBLIC).sort("updatedAt", -1)
    return [found(row) for row in rows]


@router.get("/{case_id}")
def open_case(case_id: Identifier, db: DB, guest: Guest) -> CaseView:
    return found(db.cases.find_one({**owned(guest.ownerId), "caseId": case_id}, PUBLIC))


@router.patch("/{case_id}")
def edit(case_id: Identifier, fields: CaseFields, db: DB, guest: Guest) -> CaseView:
    values = fields.model_dump(exclude_unset=True)
    values["updatedAt"] = datetime.now(UTC)
    return found(db.cases.find_one_and_update(
        {**owned(guest.ownerId), "caseId": case_id}, {"$set": values},
        projection=PUBLIC, return_document=ReturnDocument.AFTER,
    ))
