"""The MCP server as a client sees it (in-process FastMCP client)."""

from __future__ import annotations

import json

import pytest
from fastmcp import Client

from neshan_mcp.createServer import create_server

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
