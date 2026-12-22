"""Shared fixtures: a clean env, and a NeshanClient backed by httpx.MockTransport."""

from __future__ import annotations

import os
from collections.abc import Callable

import httpx
import pytest

from neshan_mcp import config
from neshan_mcp.services import client as client_module
from neshan_mcp.services.client import NeshanClient
from tests.helpers import json_response


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """No test sees the developer's real NESHAN_* variables (or a stray .env)."""
    for name in list(os.environ):
        if name.startswith("NESHAN_"):
            monkeypatch.delenv(name)


@pytest.fixture
def global_key(monkeypatch):
    monkeypatch.setenv("NESHAN_API_KEY", "global-key")
    return "global-key"


@pytest.fixture
def sleeps(monkeypatch):
    """Record retry back-off delays instead of actually sleeping."""
    delays: list[float] = []

    async def fake_sleep(delay):
        delays.append(delay)

    monkeypatch.setattr(client_module.asyncio, "sleep", fake_sleep)
    return delays


@pytest.fixture
async def make_client(sleeps):
    """Build a NeshanClient whose requests go to `handler(request) -> Response`.

    Every request is recorded on `client.requests`.
    """
    created: list[NeshanClient] = []

    def _make(handler: Callable[[httpx.Request], httpx.Response] | None = None) -> NeshanClient:
        handler = handler or (lambda request: json_response({"ok": True}))
        requests: list[httpx.Request] = []

        def record(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return handler(request)

        client = NeshanClient()
        client._client = httpx.AsyncClient(
            base_url=config.settings.base_url, transport=httpx.MockTransport(record)
        )
        client.requests = requests  # type: ignore[attr-defined]
        created.append(client)
        return client

    yield _make
    for client in created:
        await client.aclose()
