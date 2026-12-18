import math
from typing import Any
from uuid import UUID

from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class DomainError(Exception):
    """Base domain exception."""
    pass


class UnregisteredEntityError(DomainError):
    """Raised when one or more (sensor_id, house_id) pairs do not exist in the database."""

    def __init__(self, missing_pairs: list[tuple[UUID, UUID]] | list[dict[str, str]]):
        self.missing_pairs = missing_pairs
        super().__init__(f"Unregistered entity pairs: {missing_pairs}")


class InvalidCursorError(DomainError):
    """Raised when an invalid cursor token is provided."""

    def __init__(self, cursor: str):
        self.cursor = cursor
        super().__init__(f"Invalid pagination cursor: {cursor}")


async def unregistered_entity_exception_handler(
    request: Request, exc: UnregisteredEntityError
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "error": "UnregisteredEntityError",
            "message": "One or more (sensor_id, house_id) pairs are not registered.",
            "missing": exc.missing_pairs,
        },
    )


async def invalid_cursor_exception_handler(
    request: Request, exc: InvalidCursorError
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "InvalidCursorError",
            "message": str(exc),
        },
    )


class InvalidZipFileError(DomainError):
    """Raised when uploaded file is not a valid zip archive."""

    def __init__(self, message: str = "Invalid zip file archive."):
        self.message = message
        super().__init__(message)


class FileCountExceededError(DomainError):
    """Raised when zip file does not contain between 1 and 4 files."""

    def __init__(self, message: str = "Zip file must contain between 1 and 4 files."):
        self.message = message
        super().__init__(message)


async def invalid_zip_file_exception_handler(
    request: Request, exc: InvalidZipFileError
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "error": "InvalidZipFileError",
            "message": exc.message,
        },
    )


async def file_count_exceeded_exception_handler(
    request: Request, exc: FileCountExceededError
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "error": "FileCountExceededError",
            "message": exc.message,
        },
    )


def _json_safe(value: Any) -> Any:
    """Replace values JSON cannot represent (NaN, ±Infinity) with strings."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


async def request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """FastAPI's default 422 handler echoes the rejected input, and crashes
    with a 500 when that input is NaN or Infinity. Make it JSON-safe first."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": _json_safe(jsonable_encoder(exc.errors()))},
    )
