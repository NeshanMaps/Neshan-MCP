"""Raw API wrappers for the search domain."""

from __future__ import annotations

import json
from typing import Any

from neshan_mcp.constants import Endpoints
from neshan_mcp.schemas.search import GeocodeInput, GeocodePlusInput, ReverseInput, SearchInput
from neshan_mcp.services.client import NeshanClient


async def search(client: NeshanClient, data: SearchInput) -> dict[str, Any]:
    return await client.get_json(
        Endpoints.SEARCH,
        service="search",
        params={"q": json.dumps(data.to_payload(), ensure_ascii=False)},
    )


async def reverse_geocode(client: NeshanClient, data: ReverseInput) -> dict[str, Any]:
    return await client.get_json(
        Endpoints.REVERSE,
        service="search",
        params={"lat": data.lat, "lng": data.lng},
    )


async def geocode(client: NeshanClient, data: GeocodeInput) -> dict[str, Any]:
    payload = {"address": data.address}
    return await client.get_json(
        Endpoints.GEOCODING,
        service="geocoding",
        params={"json": json.dumps(payload, ensure_ascii=False)},
    )


async def geocode_plus(client: NeshanClient, data: GeocodePlusInput) -> dict[str, Any]:
    return await client.get_json(
        Endpoints.GEOCODING_PLUS,
        service="geocoding",
        params={"json": json.dumps(data.to_payload(), ensure_ascii=False)},
    )
