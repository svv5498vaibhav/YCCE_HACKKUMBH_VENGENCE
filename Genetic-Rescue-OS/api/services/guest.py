from datetime import UTC, datetime
from hashlib import sha256
from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from pymongo.database import Database

from api.schemas.documents import Session

COOKIE = "gro_guest"


def database(request: Request, response: Response) -> Database:
    response.headers["Cache-Control"] = "no-store"
    service = request.app.state.database
    if not service.initialized and service.check() != "connected":
        raise HTTPException(503, "Database unavailable. Please retry.")
    return service.db


DB = Annotated[Database, Depends(database)]


def session_key(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def check_origin(request: Request) -> None:
    settings = request.app.state.settings
    origin = request.headers.get("origin")
    allowed = {str(settings.frontend_url).rstrip("/"), str(settings.backend_url).rstrip("/")}
    if origin is not None and origin not in allowed:
        raise HTTPException(403, "Untrusted request origin.")


def guest_session(request: Request, db: DB) -> Session:
    token = request.cookies.get(COOKIE)
    row = token and db.sessions.find_one(
        {"sessionId": session_key(token), "expiresAt": {"$gt": datetime.now(UTC)}},
        {"_id": 0},
    )
    if not row:
        raise HTTPException(401, "Demo session expired or missing.")
    guest = Session.model_validate(row)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        check_origin(request)
        supplied = request.headers.get("x-csrf-token", "")
        if not compare_digest(supplied.encode(), guest.csrfToken.encode()):
            raise HTTPException(403, "Invalid session token. Reload the workspace.")
    return guest


Guest = Annotated[Session, Depends(guest_session)]
