"""End to end: start `neshan-mcp` as a subprocess and talk MCP over stdio."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

pytestmark = pytest.mark.integration


def _server_params(tmp_path: Path, **env: str) -> StdioServerParameters:
    script = shutil.which("neshan-mcp", path=str(Path(sys.executable).parent))
    if script is None:
        pytest.skip("neshan-mcp entry point is not installed (pip install -e .)")
    base = {k: v for k, v in os.environ.items() if not k.startswith("NESHAN_")}
    # Unroutable base URL: a request that does go out fails fast instead of hitting Neshan.
    base.update(
        {"NESHAN_BASE_URL": "http://127.0.0.1:9", "NESHAN_MAX_RETRIES": "0", "NESHAN_TIMEOUT": "2"}
    )
    base.update(env)
    return StdioServerParameters(command=script, env=base, cwd=str(tmp_path))


async def test_latest_protocol_and_server_info(tmp_path):
    async with Client(_server_params(tmp_path)) as client:
        assert client.protocol_version == "2026-07-28"
        assert client.server_info.name == "neshan-mcp"
        tools = await client.list_tools()
        assert len(tools.tools) == 25


async def test_per_service_key_reaches_the_network_layer(tmp_path):
    async with Client(_server_params(tmp_path, NESHAN_KEY_ROUTING="r")) as client:
        no_key = await client.call_tool("neshan_search", {"term": "x", "lat": 35.7, "lng": 51.4})
        assert no_key.is_error
        assert "NESHAN_KEY_SEARCH" in json.loads(no_key.content[0].text)["message"]

        # routing has a key, so the request is attempted and fails on the network instead.
        routed = await client.call_tool(
            "neshan_direction",
            {"origin_lat": 35.7, "origin_lng": 51.4, "dest_lat": 35.8, "dest_lng": 51.5},
        )
        assert routed.is_error
        assert "Network failure" in json.loads(routed.content[0].text)["message"]
