from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.testclient import TestClient

from monitor_fuzzy_dollop import main as main_module
from monitor_fuzzy_dollop.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def _pool_with_connection(conn) -> MagicMock:
    pool = MagicMock()
    pool.connection.return_value.__aenter__ = AsyncMock(return_value=conn)
    pool.connection.return_value.__aexit__ = AsyncMock(return_value=None)
    return pool


def test_ready_ok_when_database_reachable(client: TestClient, monkeypatch) -> None:
    conn = MagicMock()
    conn.execute = AsyncMock()
    monkeypatch.setattr(main_module, "get_pool", lambda: _pool_with_connection(conn))

    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    conn.execute.assert_awaited_once_with("SELECT 1")


def test_ready_503_when_database_unreachable(client: TestClient, monkeypatch) -> None:
    conn = MagicMock()
    conn.execute = AsyncMock(side_effect=OSError("connection refused"))
    monkeypatch.setattr(main_module, "get_pool", lambda: _pool_with_connection(conn))

    response = client.get("/ready")
    assert response.status_code == 503


def test_ready_503_when_pool_not_initialized(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 503


def test_pool_validates_connections_on_checkout(monkeypatch) -> None:
    import asyncio
    from psycopg_pool import AsyncConnectionPool
    from monitor_fuzzy_dollop.db import pool as pool_module

    created = {}
    real_check = AsyncConnectionPool.check_connection

    class FakePool:
        check_connection = real_check

        def __init__(self, **kwargs):
            created.update(kwargs)

        async def open(self, wait=False, timeout=None):
            created["open_wait"] = wait

        async def close(self):
            pass

    monkeypatch.setattr(pool_module, "AsyncConnectionPool", FakePool)
    monkeypatch.setattr(pool_module, "pool", None)

    async def run():
        await pool_module.init_pool()
        await pool_module.close_pool()

    asyncio.run(run())
    assert created["check"] is real_check
    assert created["open_wait"] is True
