from fastapi import APIRouter, HTTPException

from api.schemas.system import ErrorResponse

AREAS = ("projects", "genomics", "safety", "population", "habitat", "reports")


def placeholder_router(area: str) -> APIRouter:
    router = APIRouter(prefix=f"/{area}", tags=[area])

    async def unavailable():
        raise HTTPException(501, f"The {area} API is not implemented yet.")

    # Document only GET on each root. Keep future subroutes explicit about their status.
    router.add_api_route("", unavailable, methods=["GET"], name=f"{area}_pending",
                         status_code=501, response_model=ErrorResponse)
    writes = ["POST", "PUT", "PATCH", "DELETE"]
    router.add_api_route("", unavailable, methods=writes, include_in_schema=False)
    router.add_api_route("/{path:path}", unavailable, methods=["GET", *writes],
                         include_in_schema=False)
    return router
