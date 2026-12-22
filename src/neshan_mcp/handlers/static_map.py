"""Handlers for the static map domain.

neshan_static_map returns the PNG inline plus a resource link whose URI encodes
the whole render request (base64url JSON). Reading that resource re-renders the
same image, so nothing is stored server-side.
"""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any

import mcp.types as mt
from fastmcp.tools import ToolResult
from fastmcp.utilities.types import Image
from pydantic import ValidationError

from neshan_mcp.errors import NeshanError, handle_api_errors
from neshan_mcp.schemas.geojson import Overlay
from neshan_mcp.schemas.static_map import StaticMapArcInput, StaticMapInput, StaticMapOutput
from neshan_mcp.services import static_map as static_map_service
from neshan_mcp.services.client import NeshanClient

STATIC_MAP_RESOURCE_PREFIX = "neshan://static-map/render/"
STATIC_MAP_RESOURCE_TEMPLATE = STATIC_MAP_RESOURCE_PREFIX + "{payload}"


def encode_render_payload(data: StaticMapInput) -> str:
    raw = json.dumps(data.model_dump(exclude_none=True), separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_render_payload(payload: str) -> StaticMapInput:
    try:
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        return StaticMapInput.model_validate_json(raw)
    except (binascii.Error, ValueError, ValidationError):
        raise ValueError(
            "Static map resource URI does not encode a valid render request."
        ) from None


async def _render(client: NeshanClient, data: StaticMapInput) -> bytes:
    try:
        return await static_map_service.static_map(client, data)
    except NeshanError as exc:
        payload = exc.payload if isinstance(exc.payload, dict) else {}
        if exc.status == 400 and payload.get("code") == "invalid_geojson":
            detail = payload.get("message")
            raise ValueError(
                "Neshan rejected the geojson overlay as invalid"
                + (f": {detail}" if detail else ".")
            ) from exc
        raise


@handle_api_errors
async def handle_static_map(
    client: NeshanClient, *, geojson: dict[str, Any] | Any = None, **kwargs
) -> ToolResult:
    if geojson is not None:
        raw = geojson.model_dump(by_alias=True) if hasattr(geojson, "model_dump") else geojson
        kwargs["geojson"] = Overlay(root=raw).to_json()
    data = StaticMapInput(**kwargs)
    png = await _render(client, data)
    uri = STATIC_MAP_RESOURCE_PREFIX + encode_render_payload(data)
    output = StaticMapOutput(image_resource_uri=uri)
    return ToolResult(
        content=[
            Image(data=png, format="png").to_image_content(),
            mt.ResourceLink(
                type="resource_link",
                uri=uri,
                name="static_map_render",
                title="Rendered static map",
                mimeType="image/png",
            ),
        ],
        structured_content=output.model_dump(),
    )


async def read_static_map_resource(client: NeshanClient, payload: str) -> bytes:
    """Back the static map resource template: decode the URI and render again."""
    return await _render(client, decode_render_payload(payload))


@handle_api_errors
async def handle_static_map_arc(client: NeshanClient, **kwargs):
    data = StaticMapArcInput(**kwargs)
    png = await static_map_service.static_map_arc(client, data)
    return Image(data=png, format="png")
