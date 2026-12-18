from datetime import datetime
from typing import Any, Optional
from uuid import UUID
import psycopg
from psycopg.rows import dict_row
from monitor_fuzzy_dollop.domain.queries import GetReadingsKeysetQuery
from monitor_fuzzy_dollop.domain.models import ReadingReadModel, PaginatedReadingsResult
from monitor_fuzzy_dollop.core.cursor import decode_cursor, encode_cursor
from monitor_fuzzy_dollop.core.exceptions import InvalidCursorError


class GetReadingsHandler:
    def __init__(self, conn: psycopg.AsyncConnection):
        self.conn = conn

    async def execute(self, query: GetReadingsKeysetQuery) -> PaginatedReadingsResult:
        cursor_time: Optional[datetime] = None
        cursor_id: Optional[UUID] = None
        if query.cursor:
            try:
                cursor_time, cursor_id = decode_cursor(query.cursor)
            except ValueError as exc:
                raise InvalidCursorError(query.cursor) from exc

        where_clauses: list[str] = []
        params: dict[str, Any] = {}

        # Within one sensor, recorded_at alone is a total order: the
        # uq_sensor_reading_time constraint makes (sensor_id, recorded_at)
        # unique. Keying the page on recorded_at only lets Postgres serve the
        # query from that unique index with a backward scan, so no dedicated
        # (sensor_id, recorded_at, id) index is needed (see ADR-001). Across
        # sensors, readings can share a recorded_at and id breaks the tie.
        single_sensor = query.sensor_id is not None

        if cursor_time is not None and cursor_id is not None:
            if single_sensor:
                where_clauses.append("recorded_at < %(cursor_time)s")
            else:
                where_clauses.append("(recorded_at, id) < (%(cursor_time)s, %(cursor_id)s)")
                params["cursor_id"] = cursor_id
            params["cursor_time"] = cursor_time

        if query.house_id is not None:
            where_clauses.append("house_id = %(house_id)s")
            params["house_id"] = query.house_id

        if query.sensor_id is not None:
            where_clauses.append("sensor_id = %(sensor_id)s")
            params["sensor_id"] = query.sensor_id

        if query.start_date is not None:
            where_clauses.append("recorded_at >= %(start_date)s")
            params["start_date"] = query.start_date

        if query.end_date is not None:
            where_clauses.append("recorded_at <= %(end_date)s")
            params["end_date"] = query.end_date

        where_sql = ""
        if where_clauses:
            where_sql = "WHERE " + " AND ".join(where_clauses)

        order_sql = "recorded_at DESC" if single_sensor else "recorded_at DESC, id DESC"

        # Fetch one row beyond the page: if it exists there is a next page.
        # This avoids handing out a cursor that leads to an empty page when the
        # remaining rows exactly fill the last page.
        params["fetch_limit"] = query.limit + 1

        sql = f"""
            SELECT id, house_id, sensor_id, recorded_at, metric_value, metadata, created_at
            FROM readings
            {where_sql}
            ORDER BY {order_sql}
            LIMIT %(fetch_limit)s
        """

        async with self.conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, params)
            rows = await cur.fetchall()

        has_more = len(rows) > query.limit
        items = [
            ReadingReadModel(
                id=row["id"],
                house_id=row["house_id"],
                sensor_id=row["sensor_id"],
                recorded_at=row["recorded_at"],
                metric_value=row["metric_value"],
                metadata=row["metadata"] if row["metadata"] is not None else {},
                created_at=row["created_at"],
            )
            for row in rows[: query.limit]
        ]

        next_cursor = None
        if has_more:
            last_item = items[-1]
            next_cursor = encode_cursor(last_item.recorded_at, last_item.id)

        return PaginatedReadingsResult(items=items, next_cursor=next_cursor)
