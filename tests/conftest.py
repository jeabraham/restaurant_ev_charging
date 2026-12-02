from __future__ import annotations

import os
import asyncio
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

# Ensure required env vars are present for tests that start the app lifespan.
# These are sentinel values; real API calls are mocked with respx.
os.environ.setdefault("OPENCHARGEMAP_API_KEY", "test_ocm_key")
os.environ.setdefault("GEOAPIFY_API_KEY", "test_geo_key")


@asynccontextmanager
async def running_app():
    ready = asyncio.Event()
    stop = asyncio.Event()

    async def serve():
        async with app.router.lifespan_context(app):
            ready.set()
            await stop.wait()

    task = asyncio.create_task(serve())
    ready_task = asyncio.create_task(ready.wait())
    try:
        done, _ = await asyncio.wait({task, ready_task}, return_when=asyncio.FIRST_COMPLETED)
        if task in done:
            await task
        yield
    finally:
        stop.set()
        await task
        ready_task.cancel()


@pytest.fixture
async def test_client():
    async with running_app():
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client
