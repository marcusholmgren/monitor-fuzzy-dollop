import contextlib
from typing import AsyncGenerator
from psycopg_pool import AsyncConnectionPool
from monitor_fuzzy_dollop.core.config import settings

pool: AsyncConnectionPool | None = None


async def init_pool() -> AsyncConnectionPool:
    global pool
    if pool is None:
        new_pool = AsyncConnectionPool(
            conninfo=settings.database_url,
            min_size=settings.min_pool_size,
            max_size=settings.max_pool_size,
            # Validate connections on checkout so stale ones (e.g. after a DB
            # restart or failover) are replaced instead of failing a request.
            check=AsyncConnectionPool.check_connection,
            open=False,
        )
        # Fail fast at startup if the database is unreachable, rather than
        # serving traffic that can only error.
        await new_pool.open(wait=True, timeout=settings.pool_open_timeout)
        pool = new_pool
    return pool


async def close_pool() -> None:
    global pool
    if pool is not None:
        await pool.close()
        pool = None


def get_pool() -> AsyncConnectionPool:
    if pool is None:
        raise RuntimeError("Database connection pool is not initialized.")
    return pool


@contextlib.asynccontextmanager
async def lifespan_pool() -> AsyncGenerator[AsyncConnectionPool, None]:
    p = await init_pool()
    try:
        yield p
    finally:
        await close_pool()
