"""MCP tool and resource definitions (thin layer delegating to handlers), one module per
domain."""

from __future__ import annotations

from fastmcp import FastMCP

from neshan_mcp.services.client import NeshanClient
from neshan_mcp.tools import (
    deeplink,
    gis,
    map_view,
    point,
    routing,
    search,
    static_map,
    traffic,
    vrp,
)

_MODULES = (search, routing, static_map, map_view, traffic, vrp, point, deeplink, gis)


def register_all(mcp: FastMCP, client: NeshanClient) -> None:
    for module in _MODULES:
        module.register(mcp, client)
