import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from monitor_fuzzy_dollop.core.cursor import decode_cursor, encode_cursor
from monitor_fuzzy_dollop.domain.queries import GetReadingsKeysetQuery
from monitor_fuzzy_dollop.handlers.get_readings import GetReadingsHandler

T0 = datetime(2026, 10, 8, 15, 30, tzinfo=timezone.utc)


def _rows(n: int) -> list[dict]:
    return [
        {
            "id": uuid4(),
            "house_id": uuid4(),
            "sensor_id": uuid4(),
            "recorded_at": T0 - timedelta(minutes=i),
            "metric_value": float(i),
            "metadata": {},
            "created_at": T0,
        }
        for i in range(n)
    ]


def _run(query: GetReadingsKeysetQuery, rows: list[dict]):
    cur = MagicMock()
    cur.__aenter__ = AsyncMock(return_value=cur)
    cur.__aexit__ = AsyncMock(return_value=None)
    cur.execute = AsyncMock()
    cur.fetchall = AsyncMock(return_value=rows)
    conn = MagicMock()
    conn.cursor.return_value = cur
    result = asyncio.run(GetReadingsHandler(conn).execute(query))
    sql, params = cur.execute.await_args.args
    return result, " ".join(sql.split()), params


def test_fetches_one_row_beyond_the_page():
    _, _, params = _run(GetReadingsKeysetQuery(limit=10), [])
    assert params["fetch_limit"] == 11


def test_extra_row_means_next_cursor_and_is_not_returned():
    rows = _rows(11)
    result, _, _ = _run(GetReadingsKeysetQuery(limit=10), rows)
    assert len(result.items) == 10
    assert result.next_cursor is not None
    assert decode_cursor(result.next_cursor) == (rows[9]["recorded_at"], rows[9]["id"])


def test_exactly_limit_rows_means_last_page():
    result, _, _ = _run(GetReadingsKeysetQuery(limit=10), _rows(10))
    assert len(result.items) == 10
    assert result.next_cursor is None


def test_unfiltered_query_keys_on_recorded_at_and_id():
    cursor = encode_cursor(T0, uuid4())
    _, sql, params = _run(GetReadingsKeysetQuery(limit=5, cursor=cursor), [])
    assert "(recorded_at, id) < (%(cursor_time)s, %(cursor_id)s)" in sql
    assert "ORDER BY recorded_at DESC, id DESC" in sql
    assert "cursor_id" in params


def test_sensor_query_keys_on_recorded_at_only():
    """(sensor_id, recorded_at) is unique, so the unique index serves the page."""
    cursor = encode_cursor(T0, uuid4())
    _, sql, params = _run(
        GetReadingsKeysetQuery(sensor_id=uuid4(), limit=5, cursor=cursor), []
    )
    assert "recorded_at < %(cursor_time)s" in sql
    assert "ORDER BY recorded_at DESC LIMIT" in sql
    assert "id) <" not in sql
    assert "cursor_id" not in params
