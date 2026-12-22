"""The MCP server as a client sees it (in-process FastMCP client)."""

from __future__ import annotations

import json

import pytest
from fastmcp import Client

from neshan_mcp.server import create_server

EXPECTED_TOOLS = {
    "neshan_search",
    "neshan_reverse_geocode",
    "neshan_geocode",
    "neshan_geocode_plus",
    "neshan_direction",
    "neshan_distance_matrix",
    "neshan_tsp",
    "neshan_map_matching",
    "neshan_isochrone",
    "neshan_static_map",
    "neshan_static_map_arc",
    "neshan_map_view",
    "neshan_traffic_analytics",
    "neshan_vrp_logistic",
    "neshan_get_point_by_hash",
    "neshan_deeplink",
    "neshan_list_search_layers",
    "neshan_distance",
    "neshan_bearing",
    "neshan_nearest_point",
    "neshan_points_within_polygon",
    "neshan_bbox",
    "neshan_area",
    "neshan_buffer",
    "neshan_decode_polyline",
}

# Tools whose result is an open-ended object (raw GeoJSON / VRP / traffic data or HTML path).
UNSTRUCTURED = {
    "neshan_isochrone",
    "neshan_map_view",
    "neshan_traffic_analytics",
    "neshan_vrp_logistic",
    "neshan_static_map_arc",
    "neshan_deeplink",
}


@pytest.fixture
async def client():
    async with Client(create_server()) as c:
        yield c


async def test_tool_list(client):
    tools = await client.list_tools()
    assert {t.name for t in tools} == EXPECTED_TOOLS
    assert all(t.description for t in tools)


async def test_coordinate_bounds_are_in_the_schema(client):
    tools = {t.name: t for t in await client.list_tools()}
    lat = tools["neshan_reverse_geocode"].input_schema["properties"]["lat"]
    assert lat["minimum"] == -90 and lat["maximum"] == 90


async def test_missing_key_is_a_tool_error(client):
    result = await client.call_tool(
        "neshan_search", {"term": "cafe", "lat": 35.7, "lng": 51.4}, raise_on_error=False
    )
    assert result.is_error
    payload = json.loads(result.content[0].text)
    assert "NESHAN_KEY_SEARCH" in payload["message"]


async def test_out_of_range_argument_is_rejected(client):
    result = await client.call_tool(
        "neshan_reverse_geocode", {"lat": 120, "lng": 51.4}, raise_on_error=False
    )
    assert result.is_error


async def test_deeplink_point(client):
    result = await client.call_tool(
        "neshan_deeplink", {"link_type": "point", "lat": 35.7, "lng": 51.4}
    )
    assert not result.is_error
    assert json.loads(result.content[0].text)["ios"] == "neshan://?ll=35.7,51.4"


async def test_deeplink_routing_requires_both_ends(client):
    result = await client.call_tool(
        "neshan_deeplink",
        {"link_type": "routing", "origin_lat": 35.7, "origin_lng": 51.4},
        raise_on_error=False,
    )
    assert result.is_error


async def test_shaped_tools_publish_an_output_schema(client):
    tools = {t.name: t for t in await client.list_tools()}
    for name in EXPECTED_TOOLS - UNSTRUCTURED:
        schema = tools[name].output_schema
        assert schema and schema.get("properties"), name


async def test_response_detail_defaults_to_compact(client):
    tools = {t.name: t for t in await client.list_tools()}
    for name in ("neshan_direction", "neshan_map_matching", "neshan_isochrone"):
        prop = tools[name].input_schema["properties"]["response_detail"]
        assert prop["default"] == "compact"
        assert prop["enum"] == ["compact", "full"]


async def test_routing_caps_are_in_the_schema(client):
    tools = {t.name: t for t in await client.list_tools()}
    assert tools["neshan_tsp"].input_schema["properties"]["waypoints"]["maxItems"] == 25
    path = tools["neshan_map_matching"].input_schema["properties"]["path_points"]
    assert path["maxItems"] == 200


async def test_search_layers_resource_matches_tool(client):
    resources = {str(r.uri) for r in await client.list_resources()}
    assert "neshan://search/layers" in resources
    (content,) = await client.read_resource("neshan://search/layers")
    from_resource = json.loads(content.text)
    from_tool = (await client.call_tool("neshan_list_search_layers", {})).structured_content
    assert from_resource == from_tool
    assert {"slug": "park", "title_fa": "پارک", "title_en": "Park"} in from_tool["layers"]


async def test_static_map_resource_template_is_listed(client):
    templates = {t.uri_template for t in await client.list_resource_templates()}
    assert "neshan://static-map/render/{payload}" in templates


async def test_gis_tools_run_without_a_key(client):
    result = await client.call_tool(
        "neshan_distance",
        {
            "origin": {"lat": 35.6892, "lng": 51.389},
            "destination": {"lat": 36.2605, "lng": 59.6168},
            "unit": "kilometers",
        },
    )
    assert result.structured_content["distance"] == pytest.approx(742.9, abs=0.1)
