import contextlib
from typing import AsyncGenerator
from fastapi import FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from monitor_fuzzy_dollop.db.pool import get_pool, lifespan_pool
from monitor_fuzzy_dollop.api.middleware import MaxBodySizeMiddleware
from monitor_fuzzy_dollop.core.config import settings
from monitor_fuzzy_dollop.core.exceptions import (
    UnregisteredEntityError,
    InvalidCursorError,
    InvalidZipFileError,
    FileCountExceededError,
)
from monitor_fuzzy_dollop.api.errors import (
    request_validation_exception_handler,
    unregistered_entity_exception_handler,
    invalid_cursor_exception_handler,
    invalid_zip_file_exception_handler,
    file_count_exceeded_exception_handler,
)
from monitor_fuzzy_dollop.api.v1.ingestion import router as ingestion_router
from monitor_fuzzy_dollop.api.v1.readings import router as readings_router
from monitor_fuzzy_dollop.api.v1.file_ingestion import router as file_ingestion_router


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    async with lifespan_pool():
        yield


app = FastAPI(
    title="monitor-fuzzy-dollop",
    description="Asynchronous API for collecting and querying IoT sensor readings",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    MaxBodySizeMiddleware,
    max_bytes=settings.max_request_bytes,
    path_limits={"/api/v1/ingest/files": settings.max_upload_bytes},
)

# Exception handlers
app.add_exception_handler(RequestValidationError, request_validation_exception_handler)
app.add_exception_handler(UnregisteredEntityError, unregistered_entity_exception_handler)
app.add_exception_handler(InvalidCursorError, invalid_cursor_exception_handler)
app.add_exception_handler(InvalidZipFileError, invalid_zip_file_exception_handler)
app.add_exception_handler(FileCountExceededError, file_count_exceeded_exception_handler)

# Routers
app.include_router(ingestion_router, prefix="/api/v1", tags=["Ingestion"])
app.include_router(readings_router, prefix="/api/v1", tags=["Readings"])
app.include_router(file_ingestion_router, prefix="/api/v1", tags=["File Ingestion"])


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Liveness: the process is up and serving. Does not touch the database."""
    return {"status": "ok"}


@app.get("/ready", tags=["Health"], response_model=None)
async def readiness_check() -> dict[str, str] | JSONResponse:
    """Readiness: the database is reachable through the pool."""
    try:
        async with get_pool().connection(timeout=2.0) as conn:
            await conn.execute("SELECT 1")
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unavailable", "database": "unreachable"},
        )
    return {"status": "ok", "database": "ok"}
