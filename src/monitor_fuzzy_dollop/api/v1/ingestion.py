from typing import Annotated
from fastapi import APIRouter, Depends, status
import psycopg

from monitor_fuzzy_dollop.api.dependencies import get_db_connection
from monitor_fuzzy_dollop.handlers.ingest_readings import IngestReadingsHandler
from monitor_fuzzy_dollop.schemas.ingestion import IngestReadingsRequest, IngestReadingsResponse

router = APIRouter()


@router.post("/readings", status_code=status.HTTP_201_CREATED, response_model=IngestReadingsResponse)
async def ingest_readings(
    payload: IngestReadingsRequest,
    conn: Annotated[psycopg.AsyncConnection, Depends(get_db_connection)],
) -> IngestReadingsResponse:
    command = payload.to_command()
    handler = IngestReadingsHandler(conn)
    inserted_count = await handler.execute(command)
    return IngestReadingsResponse(inserted=inserted_count)
