"""Run against an isolated, migrated PostgreSQL instance."""
import asyncio
import time
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

from sqlalchemy import text

from app.db import AsyncSessionLocal, async_engine
from app.main import lifespan


async def concurrent_reads():
    ready = asyncio.Event()
    pids = []

    async def query():
        async with AsyncSessionLocal() as session:
            pids.append(await session.scalar(text('SELECT pg_backend_pid()')))
            if len(pids) == 2:
                ready.set()
            await asyncio.wait_for(ready.wait(), timeout=5)
            await session.execute(text('SELECT pg_sleep(0.4)'))

    start = time.monotonic()
    await asyncio.gather(query(), query())
    assert len(set(pids)) == 2, 'Concurrent tasks must use separate database connections'
    assert time.monotonic() - start < 0.95, 'Database waits did not overlap'
    assert async_engine.pool.checkedout() == 0


async def rollback_on_exit():
    async with AsyncSessionLocal() as session:
        await session.execute(text("INSERT INTO model_connections (id, name, protocol, base_url) VALUES ('async-rollback', 'temporary', 'openai', 'https://example.com')"))
    async with AsyncSessionLocal() as session:
        assert await session.scalar(text("SELECT count(*) FROM model_connections WHERE id = 'async-rollback'")) == 0
    assert async_engine.pool.checkedout() == 0


async def cancellation_releases_connection():
    started = asyncio.Event()

    async def query():
        async with AsyncSessionLocal() as session:
            await session.execute(text('SELECT 1'))
            started.set()
            await session.execute(text('SELECT pg_sleep(10)'))

    task = asyncio.create_task(query())
    await asyncio.wait_for(started.wait(), timeout=5)
    await asyncio.sleep(0.1)
    task.cancel()
    try:
        await asyncio.wait_for(task, timeout=5)
    except asyncio.CancelledError:
        pass
    else:
        raise AssertionError('Expected cancellation')
    assert async_engine.pool.checkedout() == 0
    async with AsyncSessionLocal() as session:
        assert await session.scalar(text('SELECT 1')) == 1


async def main():
    try:
        dispose = AsyncMock()
        with patch('app.main.async_engine', SimpleNamespace(dispose=dispose)):
            async with lifespan(None):
                pass
            dispose.assert_awaited_once()
        await concurrent_reads()
        await rollback_on_exit()
        await cancellation_releases_connection()
        print('async database concurrency, rollback and cancellation passed')
    finally:
        await async_engine.dispose()


asyncio.run(main())
