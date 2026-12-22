"""Handler logic on top of the API: mode rules, deeplinks, post-processing."""

from __future__ import annotations

import math

import httpx
import pytest
from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import Image

from neshan_mcp import handlers
from neshan_mcp.handlers.point import _mercator_to_wgs84
from neshan_mcp.utils.deeplinks import point_links, routing_links
from tests.helpers import PNG, json_response

ROUTE = {"origin_lat": 35.7, "origin_lng": 51.4, "dest_lat": 35.8, "dest_lng": 51.5}


@pytest.mark.parametrize(
    "extra",
    [
        {"vehicle": "motorcycle"},
        {"waypoints": [[35.75, 51.45]]},
        {"avoid_odd_even_zone": True},
        {"bearing": 10},
    ],
)
async def test_historical_rejects_unsupported_options(make_client, global_key, extra):
    client = make_client()
    with pytest.raises(ToolError, match="not supported"):
        await handlers.handle_direction(
            client,
            **ROUTE,
            traffic_mode="historical",
            routing_type="DepartAt",
            date_time="2026-12-23T08:00",
            **extra,
        )
    assert client.requests == []


async def test_historical_requires_time(make_client, global_key):
    with pytest.raises(ToolError, match="required"):
        await handlers.handle_direction(make_client(), **ROUTE, traffic_mode="historical")


async def test_time_options_only_for_historical(make_client, global_key):
    with pytest.raises(ToolError, match="only apply"):
        await handlers.handle_direction(make_client(), **ROUTE, date_time="2026-12-23T08:00")


async def test_no_traffic_rejects_bearing(make_client, global_key):
    with pytest.raises(ToolError, match="bearing"):
        await handlers.handle_direction(
            make_client(), **ROUTE, traffic_mode="no_traffic", bearing=5
        )


async def test_direction_attaches_links(make_client, global_key):
    client = make_client(lambda r: json_response({"routes": [], "unused": None}))
    result = await handlers.handle_direction(client, **ROUTE, vehicle="motorcycle")
    assert result["neshan_links"] == routing_links(35.7, 51.4, 35.8, 51.5, "motorcycle")
    assert "unused" not in result


async def test_search_flags_verified_details(make_client, global_key):
    items = [{"title": "a", "poiHash": "h"}, {"title": "b"}]
    client = make_client(lambda r: json_response({"items": items}))
    result = await handlers.handle_search(client, "cafe", 35.7, 51.4)
    assert [i["verified_details_available"] for i in result["items"]] == [True, False]


async def test_reverse_geocode_links(make_client, global_key):
    client = make_client(lambda r: json_response({"formatted_address": "x"}))
    result = await handlers.handle_reverse_geocode(client, 35.7, 51.4)
    assert result["neshan_links"] == point_links(35.7, 51.4)


@pytest.mark.parametrize(
    ("payload", "has_links"),
    [
        ({"location": {"x": 1}, "lat": 35.7, "lng": 51.4}, True),
        ({"latitude": 1.0, "longitude": 2.0}, True),
        ({"status": "x"}, False),
    ],
)
async def test_geocode_links_only_when_coordinates(make_client, global_key, payload, has_links):
    client = make_client(lambda r: json_response(payload))
    result = await handlers.handle_geocode(client, "Azadi")
    assert ("neshan_links" in result) is has_links


def _wgs84_to_mercator(lat: float, lng: float) -> tuple[float, float]:
    half = 20037508.342789244
    x = lng / 180.0 * half
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * half / math.pi
    return x, y


@pytest.mark.parametrize(
    ("lat", "lng"), [(35.6892, 51.389), (36.2972, 59.6067), (0.0, 0.0), (-33.86, 151.21)]
)
def test_mercator_round_trip(lat, lng):
    assert _mercator_to_wgs84(*_wgs84_to_mercator(lat, lng)) == pytest.approx((lat, lng), abs=1e-9)


async def test_point_links_from_mercator(make_client, global_key):
    x, y = _wgs84_to_mercator(35.6892, 51.389)
    client = make_client(lambda r: json_response({"location": {"x": x, "y": y}}))
    result = await handlers.handle_get_point(client, poi_hash="abc")
    assert result["neshan_links"]["android_web"].startswith("https://nshn.ir/?lat=35.6892")


async def test_traffic_returns_data_then_image(make_client, global_key):
    def api(request):
        if request.url.path == "/maps/traffic.png":
            return httpx.Response(200, content=PNG)
        return json_response(
            {"kpi": 2, "chart": [], "staticMapUrl": "https://api.neshan.org/maps/traffic.png?sig=1"}
        )

    client = make_client(api)
    result = await handlers.handle_traffic_analytics(client, lat=35.7, lng=51.4)
    assert isinstance(result, list) and len(result) == 2
    data, image = result
    assert data["kpi"] == 2
    assert isinstance(image, Image)
    assert [r.url.path for r in client.requests] == [
        "/navigation/traffic/analytics/v0.1",
        "/maps/traffic.png",
    ]
    assert client.requests[1].headers["Api-Key"] == global_key


async def test_traffic_without_map_returns_dict(make_client, global_key):
    client = make_client(lambda r: json_response({"kpi": 1}))
    assert await handlers.handle_traffic_analytics(client, lat=35.7, lng=51.4) == {"kpi": 1}


def test_routing_links_vehicle_mapping():
    links = routing_links(1, 2, 3, 4, "pedestrian")
    assert links["android_web"].endswith("vehicle=d")  # Android/Web has no walking mode
    assert links["ios"].endswith("vehicle=w")
