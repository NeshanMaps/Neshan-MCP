"""Handlers for the map domain (static map)."""

from __future__ import annotations

from fastmcp.utilities.types import Image

from ..schemas.map import StaticMapArcInput, StaticMapInput
from ..services import NeshanClient, mapService
from ..utils import handle_api_errors


@handle_api_errors
async def handle_static_map(client: NeshanClient, **kwargs):
    data = StaticMapInput(**kwargs)
    png = await mapService.static_map(client, data)
    return Image(data=png, format="png")


@handle_api_errors
async def handle_static_map_arc(client: NeshanClient, **kwargs):
    data = StaticMapArcInput(**kwargs)
    png = await mapService.static_map_arc(client, data)
    return Image(data=png, format="png")
