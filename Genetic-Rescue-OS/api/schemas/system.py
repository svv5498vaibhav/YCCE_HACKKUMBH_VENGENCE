from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    mongodb: Literal["connected", "disconnected", "setup_failed"]


class Version(BaseModel):
    name: str
    version: str
    schemaVersion: Literal[1] = 1


class Error(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: Error
