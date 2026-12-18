from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import AwareDatetime

from api.schemas.documents import Session
from api.services.guest import COOKIE, DB, Guest, check_origin, session_key
from shared.contracts import Contract

router = APIRouter(prefix="/auth", tags=["guest"])


class GuestView(Contract):
    expiresAt: AwareDatetime
    csrfToken: str


@router.post("/demo", status_code=201)
def start(request: Request, response: Response, db: DB) -> GuestView:
    check_origin(request)
    # The initial request has no CSRF token yet. Require a non-simple request.
    if request.headers.get("x-requested-with") != "JudgeDemo":
        raise HTTPException(403, "Missing demo request header.")
    previous = request.cookies.get(COOKIE)
    if previous and db.sessions.find_one({
        "sessionId": session_key(previous), "expiresAt": {"$gt": datetime.now(UTC)},
    }):
        raise HTTPException(409, "A demo is already open. Reload to resume.")
    settings = request.app.state.settings
    ttl = settings.demo_ttl_seconds
    token = token_urlsafe(32)
    session = Session(
        sessionId=session_key(token), ownerId=token_urlsafe(24), csrfToken=token_urlsafe(32),
        expiresAt=datetime.now(UTC) + timedelta(seconds=ttl),
    )
    db.sessions.insert_one(session.model_dump())
    response.set_cookie(
        COOKIE, token, max_age=ttl, expires=session.expiresAt, path="/api",
        httponly=True, secure=settings.frontend_url.scheme == "https", samesite="strict",
    )
    return GuestView(expiresAt=session.expiresAt, csrfToken=session.csrfToken)


@router.get("/session")
def current(guest: Guest) -> GuestView:
    return GuestView(expiresAt=guest.expiresAt, csrfToken=guest.csrfToken)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: DB, guest: Guest) -> None:
    db.sessions.delete_one({"sessionId": guest.sessionId})
    response.delete_cookie(COOKIE, path="/api", httponly=True, samesite="strict",
                           secure=request.app.state.settings.frontend_url.scheme == "https")
