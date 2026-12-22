"""Handler logic on top of the API: mode rules, deeplinks, post-processing."""

from __future__ import annotations

import httpx
import pytest
from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import Image

from neshan_mcp import handlers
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
    dumped = result.model_dump()
    assert dumped == {
        "is_ambiguous": False,
        "neshan_links": routing_links(35.7, 51.4, 35.8, 51.5, "motorcycle"),
    }


DIRECTION = {
    "routes": [
        {
            "legs": [{"distance": {"value": 5000, "text": "5 km"}, "duration": {"value": 600}}],
            "overview_polyline": {"points": "primary"},
        },
        {
            "legs": [
                {"distance": {"value": 1000, "text": "1 km"}, "duration": {"value": 60}},
                {"distance": {"value": 2000, "text": "2 km"}, "duration": {"value": 90}},
            ],
            "overview_polyline": "alternative",
        },
    ]
}


async def test_direction_compact_projection(make_client, global_key):
    client = make_client(lambda r: json_response(DIRECTION))
    result = (await handlers.handle_direction(client, **ROUTE, alternative=True)).model_dump()
    assert result["distance_value"] == 5000
    assert result["distance_text"] == "5 km"
    assert result["duration_value"] == 600
    assert "overview_polyline" not in result
    # Multi-leg route: values are summed and per-leg text is dropped.
    assert result["alternative_routes"] == [{"distance_value": 3000, "duration_value": 150}]
    assert result["is_ambiguous"] is True


async def test_direction_full_keeps_polylines(make_client, global_key):
    client = make_client(lambda r: json_response(DIRECTION))
    result = (await handlers.handle_direction(client, **ROUTE, response_detail="full")).model_dump()
    assert result["overview_polyline"] == "primary"
    assert result["alternative_routes"][0]["overview_polyline"] == "alternative"


async def test_historical_direction_is_projected(make_client, global_key):
    client = make_client(lambda r: json_response(DIRECTION))
    result = await handlers.handle_direction(
        client,
        **ROUTE,
        traffic_mode="historical",
        routing_type="DepartAt",
        date_time="2026-12-23T08:00",
    )
    assert result.distance_value == 5000
    assert result.neshan_links.android_web.endswith("vehicle=d")


async def test_search_projection(make_client, global_key):
    items = [
        {
            "title": "a",
            "address": "",
            "type": "cafe",
            "location": {"x": 51.4, "y": 35.7},
            "distance": 120,
            "poiHash": "h",
        },
        {"title": "b", "category": "park"},
    ]
    client = make_client(lambda r: json_response({"items": items}))
    result = (await handlers.handle_search(client, "cafe", 35.7, 51.4)).model_dump()
    first, second = result["items"]
    assert first == {
        "title": "a",
        "category": "cafe",
        "lat": 35.7,
        "lng": 51.4,
        "distance": 120,
        "poi_hash": "h",
        "verified_details_available": True,
        "neshan_links": point_links(35.7, 51.4),
    }
    assert second == {"title": "b", "category": "park", "verified_details_available": False}
    assert result["is_ambiguous"] is True


async def test_search_limit_truncates(make_client, global_key):
    items = [{"title": str(i)} for i in range(30)]
    client = make_client(lambda r: json_response({"items": items}))
    result = await handlers.handle_search(client, "x", 35.7, 51.4, limit=3)
    assert [i.title for i in result.items] == ["0", "1", "2"]
    result = await handlers.handle_search(client, "x", 35.7, 51.4, limit=100)
    assert len(result.items) == 25


async def test_reverse_geocode_projection(make_client, global_key):
    raw = {
        "formatted_address": "x",
        "state": "Tehran",
        "village": "",
        "in_traffic_zone": False,
        "municipality_zone": "6",
    }
    client = make_client(lambda r: json_response(raw))
    result = (await handlers.handle_reverse_geocode(client, 35.7, 51.4)).model_dump()
    assert result == {
        "formatted_address": "x",
        "province": "Tehran",
        "municipality_zone": "6",
        "in_traffic_zone": False,
        "neshan_links": point_links(35.7, 51.4),
    }


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"items": [{"location": {"latitude": 35.7, "longitude": 51.4}, "city": "T"}]}, 1),
        ({"location": {"x": 51.4, "y": 35.7}}, 1),
        ({"lat": 35.7, "lng": 51.4}, 1),
        ({"status": "x"}, 0),
    ],
)
async def test_geocode_projection_shapes(make_client, global_key, payload, expected):
    client = make_client(lambda r: json_response(payload))
    result = await handlers.handle_geocode(client, "Azadi")
    assert len(result.items) == expected
    if expected:
        assert (result.items[0].lat, result.items[0].lng) == (35.7, 51.4)
        assert result.items[0].neshan_links.ios == "neshan://?ll=35.7,51.4"
    assert result.is_ambiguous is False


async def test_geocode_plus_marks_ambiguous(make_client, global_key):
    item = {"location": {"latitude": 35.7, "longitude": 51.4}, "unMatchedTerm": "pelak 9"}
    client = make_client(lambda r: json_response({"items": [item, item]}))
    result = await handlers.handle_geocode_plus(client, address="x")
    assert result.is_ambiguous is True
    assert result.items[0].unmatched_term == "pelak 9"


async def test_point_reads_location_as_degrees(make_client, global_key):
    raw = {
        "name": "Tajrish",
        "phoneNumber": "021",
        "website": "",
        "layer": {"slug": "town_square", "title": "Square", "icon": "https://i"},
        "location": {"x": 51.4288, "y": 35.8069},
        "socialNetworks": [],
    }
    client = make_client(lambda r: json_response(raw))
    result = (await handlers.handle_get_point(client, poi_hash=" abc ")).model_dump()
    assert result == {
        "name": "Tajrish",
        "phone_number": "021",
        "category": {"slug": "town_square", "title": "Square", "icon_url": "https://i"},
        "lat": 35.8069,
        "lng": 51.4288,
        "neshan_links": point_links(35.8069, 51.4288),
    }
    assert client.requests[0].url.params["hash"] == "abc"


async def test_point_not_found_is_friendly(make_client, global_key):
    client = make_client(lambda r: json_response({"message": "nope"}, status=404))
    with pytest.raises(ToolError, match="No place found"):
        await handlers.handle_get_point(client, poi_hash="x")


async def test_distance_matrix_projection(make_client, global_key):
    raw = {
        "rows": [
            {
                "elements": [
                    {"distance": {"value": 1}, "duration": {"value": 2}, "status": "OK"},
                    {"duration": {"value": 3}, "status": "ZERO_RESULTS"},
                ]
            }
        ]
    }
    client = make_client(lambda r: json_response(raw))
    result = await handlers.handle_distance_matrix(client, [[35.7, 51.4]], [[1, 2], [3, 4]])
    assert result.model_dump() == {
        "distances": [[1, None]],
        "durations": [[2, 3]],
        "statuses": [["OK", "ZERO_RESULTS"]],
    }


async def test_tsp_projection_drops_incomplete_stops(make_client, global_key):
    raw = {
        "points": [
            {"index": 0, "location": [35.7, 51.36], "name": "A"},
            {"index": 2, "location": [35.71, 51.39], "name": ""},
            {"location": [35.72, 51.4]},
        ]
    }
    client = make_client(lambda r: json_response(raw))
    result = await handlers.handle_tsp(client, waypoints=[[35.7, 51.36], [35.71, 51.39]])
    assert result.order == [0, 2]
    assert result.model_dump()["stops"][1] == {"index": 2, "lat": 35.71, "lng": 51.39}


@pytest.mark.parametrize(("detail", "has_polyline"), [("compact", False), ("full", True)])
async def test_map_matching_projection(make_client, global_key, detail, has_polyline):
    raw = {
        "geometry": "abc",
        "snappedPoints": [
            {"location": {"latitude": 36.3, "longitude": 59.5}, "originalIndex": 0},
            {"location": {"latitude": 36.31}, "originalIndex": 1},
        ],
    }
    client = make_client(lambda r: json_response(raw))
    result = await handlers.handle_map_matching(
        client, [[36.3, 59.5], [36.31, 59.56]], response_detail=detail
    )
    dumped = result.model_dump()
    assert dumped["snapped_points"] == [{"lat": 36.3, "lng": 59.5, "original_index": 0}]
    assert ("matched_polyline" in dumped) is has_polyline


ISOCHRONE = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {"time": 600},
            "geometry": {"type": "Polygon", "coordinates": [[[51.4, 35.7], [51.41, 35.71]]]},
        }
    ],
}


async def test_isochrone_compact_trims_geometry(make_client, global_key):
    client = make_client(lambda r: json_response(ISOCHRONE))
    result = await handlers.handle_isochrone(client, lat=35.7, lng=51.4, time=10)
    geometry = result["features"][0]["geometry"]
    assert geometry == {"type": "Polygon", "coordinates": {"omitted": True, "point_count": 2}}
    assert result["features"][0]["properties"] == {"time": 600}


async def test_isochrone_full_passes_through(make_client, global_key):
    client = make_client(lambda r: json_response(ISOCHRONE))
    result = await handlers.handle_isochrone(
        client, response_detail="full", lat=35.7, lng=51.4, distance=2
    )
    assert result == ISOCHRONE


@pytest.mark.parametrize("limits", [{}, {"time": 5, "distance": 1}])
async def test_isochrone_needs_exactly_one_limit(make_client, global_key, limits):
    client = make_client()
    with pytest.raises(ToolError, match="one of"):
        await handlers.handle_isochrone(client, lat=35.7, lng=51.4, **limits)
    assert client.requests == []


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
