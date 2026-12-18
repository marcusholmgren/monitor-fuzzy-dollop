import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from datetime import datetime, timezone
from starlette.testclient import TestClient

from monitor_fuzzy_dollop.main import app
from monitor_fuzzy_dollop.api.dependencies import get_db_connection


@pytest.fixture
def mock_conn():
    conn = MagicMock()
    # Mock transaction context manager
    conn.transaction.return_value.__aenter__ = AsyncMock(return_value=None)
    conn.transaction.return_value.__aexit__ = AsyncMock(return_value=None)

    # Mock cursor context manager
    cursor = MagicMock()
    cursor.__aenter__ = AsyncMock(return_value=cursor)
    cursor.__aexit__ = AsyncMock(return_value=None)
    cursor.execute = AsyncMock(return_value=None)
    cursor.executemany = AsyncMock(return_value=None)
    cursor.fetchall = AsyncMock(return_value=[])
    cursor.rowcount = 1

    conn.cursor.return_value = cursor
    return conn


@pytest.fixture
def client(mock_conn):
    # No `with` block: the lifespan would open a real pool against Postgres.
    app.dependency_overrides[get_db_connection] = lambda: mock_conn
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_ingest_readings_success(client, mock_conn):
    sensor_id = str(uuid4())
    house_id = str(uuid4())
    payload = [
        {
            "sensor_id": sensor_id,
            "house_id": house_id,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "metric_value": 22.5,
            "metadata": {"unit": "C"},
        }
    ]

    response = client.post("/api/v1/readings", json=payload)
    assert response.status_code == 201
    assert response.json() == {"inserted": 1}


def test_ingest_readings_unregistered_entity(client, mock_conn):
    sensor_id = str(uuid4())
    house_id = str(uuid4())
    payload = [
        {
            "sensor_id": sensor_id,
            "house_id": house_id,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "metric_value": 22.5,
        }
    ]

    cursor = mock_conn.cursor.return_value.__aenter__.return_value
    cursor.fetchall = AsyncMock(return_value=[(sensor_id, house_id)])

    response = client.post("/api/v1/readings", json=payload)
    assert response.status_code == 422
    data = response.json()
    assert data["error"] == "UnregisteredEntityError"
    assert len(data["missing"]) == 1


def test_ingest_readings_idempotency_zero_inserted(client, mock_conn):
    sensor_id = str(uuid4())
    house_id = str(uuid4())
    payload = [
        {
            "sensor_id": sensor_id,
            "house_id": house_id,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "metric_value": 22.5,
        }
    ]

    cursor = mock_conn.cursor.return_value.__aenter__.return_value
    cursor.fetchall = AsyncMock(return_value=[])  # All registered
    cursor.rowcount = 0  # Conflict resulted in 0 inserted

    response = client.post("/api/v1/readings", json=payload)
    assert response.status_code == 201
    assert response.json() == {"inserted": 0}


def test_get_readings_success(client, mock_conn):
    reading_id = uuid4()
    house_id = uuid4()
    sensor_id = uuid4()
    now = datetime.now(timezone.utc)

    cursor = mock_conn.cursor.return_value.__aenter__.return_value
    cursor.fetchall = AsyncMock(
        return_value=[
            {
                "id": reading_id,
                "house_id": house_id,
                "sensor_id": sensor_id,
                "recorded_at": now,
                "metric_value": 42.0,
                "metadata": {},
                "created_at": now,
            }
        ]
    )

    response = client.get("/api/v1/readings?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == str(reading_id)
    assert data["next_cursor"] is None


def _reading(**overrides):
    item = {
        "sensor_id": str(uuid4()),
        "house_id": str(uuid4()),
        "recorded_at": "2024-06-20T14:10:00+00:00",
        "metric_value": 22.5,
    }
    item.update(overrides)
    return item


def test_ingest_rejects_naive_recorded_at(client, mock_conn):
    response = client.post("/api/v1/readings", json=[_reading(recorded_at="2024-06-20T14:10:00")])
    assert response.status_code == 422
    mock_conn.cursor.return_value.executemany.assert_not_called()


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_ingest_rejects_non_finite_metric_value(client, value):
    body = '[{"sensor_id": "%s", "house_id": "%s", "recorded_at": "2024-06-20T14:10:00Z", "metric_value": %s}]' % (
        uuid4(), uuid4(), value,
    )
    response = client.post(
        "/api/v1/readings", content=body, headers={"content-type": "application/json"}
    )
    assert response.status_code == 422


def test_ingest_rejects_oversized_batch(client, monkeypatch):
    from monitor_fuzzy_dollop.core.config import settings

    response = client.post(
        "/api/v1/readings", json=[_reading() for _ in range(settings.max_batch_size + 1)]
    )
    assert response.status_code == 422


def test_ingest_rejects_oversized_metadata(client):
    from monitor_fuzzy_dollop.core.config import settings

    big = {"blob": "x" * settings.max_metadata_bytes}
    response = client.post("/api/v1/readings", json=[_reading(metadata=big)])
    assert response.status_code == 422


def test_ingest_rejects_oversized_body(client):
    from monitor_fuzzy_dollop.core.config import settings

    body = b"[" + b" " * settings.max_request_bytes + b"]"
    response = client.post(
        "/api/v1/readings", content=body, headers={"content-type": "application/json"}
    )
    assert response.status_code == 413


def test_ingest_rejects_oversized_chunked_body(client):
    from monitor_fuzzy_dollop.core.config import settings

    def chunks():
        yield b"["
        for _ in range(settings.max_request_bytes // 65536 + 2):
            yield b" " * 65536
        yield b"]"

    response = client.post(
        "/api/v1/readings", content=chunks(), headers={"content-type": "application/json"}
    )
    assert response.status_code == 413


def test_get_readings_rejects_naive_date_filter(client):
    response = client.get("/api/v1/readings", params={"start_date": "2024-01-01T00:00:00"})
    assert response.status_code == 422


def test_get_readings_accepts_aware_date_filter(client, mock_conn):
    response = client.get("/api/v1/readings", params={"start_date": "2024-01-01T00:00:00+00:00"})
    assert response.status_code == 200


def test_ingest_passes_ids_derived_from_recorded_at(client, mock_conn):
    from monitor_fuzzy_dollop.core.uuid7 import uuid7_from_datetime

    response = client.post(
        "/api/v1/readings",
        json=[
            _reading(recorded_at="2018-05-14T12:00:00Z"),
            _reading(recorded_at="2026-10-08T15:30:00.123456+00:00"),
        ],
    )
    assert response.status_code == 201
    records = mock_conn.cursor.return_value.executemany.await_args.args[1]
    for record in records:
        reading_id, recorded_at = record[0], record[3]
        assert reading_id.version == 7
        assert reading_id.int >> 80 == uuid7_from_datetime(recorded_at).int >> 80


def test_ingest_rejects_pre_epoch_recorded_at(client):
    response = client.post("/api/v1/readings", json=[_reading(recorded_at="1969-12-31T23:59:59Z")])
    assert response.status_code == 422
