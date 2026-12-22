"""Static map: GeoJSON overlay conversion and caps, resource link, re-render."""

from __future__ import annotations

import json

import pytest
from fastmcp.exceptions import ToolError
from pydantic import ValidationError

from neshan_mcp import handlers
from neshan_mcp.handlers.static_map import (
    STATIC_MAP_RESOURCE_PREFIX,
    decode_render_payload,
    read_static_map_resource,
)
from neshan_mcp.schemas.geojson import MAX_GEOJSON_COORDINATES, Overlay
from tests.helpers import PNG, json_response

CENTER = {"lat": 35.7, "lng": 51.4}


def _png(request):
    return __import__("httpx").Response(200, content=PNG)


def test_overlay_converts_to_lng_lat():
    overlay = Overlay(
        root={
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [{"lat": 35.7, "lng": 51.4}, {"lat": 35.8, "lng": 51.5}],
                    },
                    "properties": {"stroke-color": "#f00", "stroke-width": 3},
                },
                {"type": "Feature", "geometry": {"type": "Point", "coordinates": CENTER}},
            ],
        }
    )
    assert overlay.to_geojson() == {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[51.4, 35.7], [51.5, 35.8]]},
                "properties": {"stroke-color": "#f00", "stroke-width": 3.0},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [51.4, 35.7]},
                "properties": {},
            },
        ],
    }


@pytest.mark.parametrize(
    "overlay",
    [
        {"type": "GeometryCollection", "geometries": []},
        {"type": "LineString", "coordinates": [CENTER]},
        {"type": "Polygon", "coordinates": [[CENTER, CENTER, CENTER]]},
        {"type": "Point", "coordinates": {"lat": 95, "lng": 51}},
        {"type": "MultiPoint", "coordinates": [CENTER] * (MAX_GEOJSON_COORDINATES + 1)},
    ],
)
def test_overlay_rejects(overlay):
    with pytest.raises(ValidationError):
        Overlay(root=overlay)


async def test_static_map_returns_image_and_resource_link(make_client, global_key):
    client = make_client(_png)
    result = await handlers.handle_static_map(
        client,
        **CENTER,
        geojson={"type": "Point", "coordinates": CENTER},
    )
    image, link = result.content
    assert image.type == "image" and link.type == "resource_link"
    uri = result.structured_content["image_resource_uri"]
    assert str(link.uri) == uri and uri.startswith(STATIC_MAP_RESOURCE_PREFIX)

    params = client.requests[0].url.params
    assert json.loads(params["geojson"]) == {"type": "Point", "coordinates": [51.4, 35.7]}

    # The URI carries the whole request, so reading it renders the same map again.
    payload = uri.removeprefix(STATIC_MAP_RESOURCE_PREFIX)
    assert decode_render_payload(payload).geojson == params["geojson"]
    assert await read_static_map_resource(client, payload) == PNG
    assert client.requests[1].url.params == params


async def test_static_map_without_overlay_sends_no_geojson(make_client, global_key):
    client = make_client(_png)
    await handlers.handle_static_map(client, **CENTER)
    assert "geojson" not in client.requests[0].url.params


@pytest.mark.parametrize("payload", ["!!!", "bm90IGpzb24", "e30"])
def test_bad_render_payload(payload):
    with pytest.raises(ValueError, match="valid render request"):
        decode_render_payload(payload)


async def test_invalid_geojson_from_upstream_is_explained(make_client, global_key):
    client = make_client(
        lambda r: json_response({"code": "invalid_geojson", "message": "bad ring"}, status=400)
    )
    with pytest.raises(ToolError, match="invalid: bad ring"):
        await handlers.handle_static_map(client, **CENTER)
