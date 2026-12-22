"""Handlers for the map domain (static map)."""

from __future__ import annotations

from fastmcp.utilities.types import Image

from neshan_mcp.errors import handle_api_errors
from neshan_mcp.schemas.static_map import StaticMapArcInput, StaticMapInput
from neshan_mcp.services import static_map as static_map_service
from neshan_mcp.services.client import NeshanClient


@handle_api_errors
async def handle_static_map(client: NeshanClient, **kwargs):
    data = StaticMapInput(**kwargs)
    png = await static_map_service.static_map(client, data)
    return Image(data=png, format="png")


@handle_api_errors
async def handle_static_map_arc(client: NeshanClient, **kwargs):
    data = StaticMapArcInput(**kwargs)
    png = await static_map_service.static_map_arc(client, data)
    return Image(data=png, format="png")
