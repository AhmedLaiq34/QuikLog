"""Public HTTP clients backed by a real tenant in an isolated database."""
import os
from uuid import uuid4

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient

from qwiklog.main import app
from qwiklog.platform.manage import seed
from tests.groq_stub import stub_groq


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(disposable_database, monkeypatch):
    token = uuid4().hex
    monkeypatch.setenv("QWIKLOG_DEMO_TOKEN", token)
    monkeypatch.setenv("QWIKLOG_TRANSCRIPTION_MODE", "disabled")
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        seed(conn, uuid4(), uuid4(), "HTTP acceptance fixture")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                           headers={"Authorization": f"Bearer {token}"}) as client:
        yield client


@pytest.fixture
def recorded(monkeypatch):
    """Model calls answer with the recorded reply for the words. Returns the request bodies."""
    return stub_groq(monkeypatch)
