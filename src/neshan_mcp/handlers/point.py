"""Handlers for the point domain (place details by poiHash)."""

from __future__ import annotations

from typing import Any

from neshan_mcp.errors import NeshanError, handle_api_errors
from neshan_mcp.schemas.point import PlaceCategory, PlaceDetailsOutput, PointInput
from neshan_mcp.services import point as point_service
from neshan_mcp.services.client import NeshanClient
from neshan_mcp.utils.deeplinks import point_links


def _text(value: Any) -> str | None:
    """The upstream sends "" for missing values; treat blank as absent."""
    if value is None:
        return None
    text = str(value)
    return text if text.strip() else None


@handle_api_errors
async def handle_get_point(client: NeshanClient, poi_hash: str) -> PlaceDetailsOutput:
    try:
        raw = await point_service.get_point(client, PointInput(hash=poi_hash.strip()))
    except NeshanError as exc:
        if exc.status == 404:
            raise ValueError(
                "No place found for this hash. Pass a poi_hash exactly as neshan_search "
                "returned it."
            ) from exc
        raise

    # location.x / location.y are plain WGS84 degrees (x = lng, y = lat), not Web Mercator.
    location = raw.get("location") or {}
    lat, lng = location.get("y"), location.get("x")
    layer = raw.get("layer") or {}
    category = PlaceCategory(
        slug=_text(layer.get("slug")),
        title=_text(layer.get("title")),
        icon_url=_text(layer.get("icon")),
    )
    has_location = lat is not None and lng is not None
    return PlaceDetailsOutput(
        name=_text(raw.get("name")),
        address=_text(raw.get("address")),
        phone_number=_text(raw.get("phoneNumber")),
        website=_text(raw.get("website")),
        category=category if category.model_dump() else None,
        lat=lat if has_location else None,
        lng=lng if has_location else None,
        social_networks=list(raw.get("socialNetworks") or []) or None,
        neshan_links=point_links(lat, lng) if has_location else None,
    )
