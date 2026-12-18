from fastapi import APIRouter, Request, Response

from api.schemas.system import Health, Version

router = APIRouter(tags=["system"])


@router.get("/health", responses={503: {"model": Health}})
def health(request: Request, response: Response) -> Health:
    mongodb = request.app.state.database.check()
    if mongodb != "connected":
        response.status_code = 503
        return Health(status="degraded", mongodb=mongodb)
    return Health(status="ok", mongodb=mongodb)


@router.get("/version")
def version(request: Request) -> Version:
    return Version(name=request.app.title, version=request.app.version)
