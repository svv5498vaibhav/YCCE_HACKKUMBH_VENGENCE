import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from starlette.exceptions import HTTPException

from api.schemas.system import Error, ErrorResponse

logger = logging.getLogger(__name__)


def error_response(status: int, code: str, message: str, headers=None) -> JSONResponse:
    body = ErrorResponse(error=Error(code=code, message=message))
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(PyMongoError)
    async def database_error(request: Request, exc: PyMongoError):
        logger.warning("Database unavailable (%s)", type(exc).__name__)
        return error_response(503, "database_unavailable", "Database unavailable. Please retry.")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        fields = [str(issue["loc"][-1]) for issue in exc.errors() if issue["loc"]]
        return error_response(422, "validation_error", "Invalid fields: " + ", ".join(fields))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        code = "not_implemented" if exc.status_code == 501 else "http_error"
        return error_response(exc.status_code, code, str(exc.detail), exc.headers)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        logger.error("Unhandled %s request error (%s)", request.method, type(exc).__name__)
        return error_response(500, "internal_error", "Unexpected server error.")
