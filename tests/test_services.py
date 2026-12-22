"""Each handler hits the right endpoint, with the right key and parameters."""

from __future__ import annotations

import json

import httpx
import pytest

from neshan_mcp import handlers
from neshan_mcp.constants import SERVICES, Endpoints, service_key_env
from tests.helpers import PNG, body_of, json_response


@pytest.fixture
def per_service_keys(monkeypatch):
    """Give every service its own key so a request reveals which service it used."""
    for service in SERVICES:
        monkeypatch.setenv(service_key_env(service), f"key-{service}")


def _png_or_json(request: httpx.Request) -> httpx.Response:
    if "static" in request.url.path:
        return httpx.Response(200, content=PNG)
    return json_response({})


VRP_ARGS = {
    "vehicles": [{"id": 1, "capacity": 5, "timeWindow": {"from": "06:00:00", "to": "18:00:00"}}],
    "jobs": [{"id": 1, "location": {"latitude": 35.7, "longitude": 51.4}}],
    "depot": {"latitude": 35.7, "longitude": 51.4},
}

ROUTE = {"origin_lat": 35.7, "origin_lng": 51.4, "dest_lat": 35.8, "dest_lng": 51.5}

CASES = [
    ("search", lambda c: handlers.handle_search(c, "cafe", 35.7, 51.4), Endpoints.SEARCH, "search"),
    (
        "reverse",
        lambda c: handlers.handle_reverse_geocode(c, 35.7, 51.4),
        Endpoints.REVERSE,
        "search",
    ),
    ("geocode", lambda c: handlers.handle_geocode(c, "Azadi"), Endpoints.GEOCODING, "geocoding"),
    (
        "geocode_plus",
        lambda c: handlers.handle_geocode_plus(c, address="Azadi"),
        Endpoints.GEOCODING_PLUS,
        "geocoding",
    ),
    (
        "direction_live",
        lambda c: handlers.handle_direction(c, **ROUTE),
        Endpoints.DIRECTION,
        "routing",
    ),
    (
        "direction_no_traffic",
        lambda c: handlers.handle_direction(c, **ROUTE, traffic_mode="no_traffic"),
        Endpoints.DIRECTION_NO_TRAFFIC,
        "routing",
    ),
    (
        "direction_typical",
        lambda c: handlers.handle_direction(c, **ROUTE, traffic_mode="typical"),
        Endpoints.DIRECTION_TYPICAL,
        "routing",
    ),
    (
        "direction_historical",
        lambda c: handlers.handle_direction(
            c,
            **ROUTE,
            traffic_mode="historical",
            routing_type="DepartAt",
            date_time="2026-12-23T08:00",
        ),
        Endpoints.DIRECTION_HISTORICAL,
        "historical",
    ),
    (
        "matrix",
        lambda c: handlers.handle_distance_matrix(c, [[35.7, 51.4]], [[35.8, 51.5]]),
        Endpoints.DISTANCE_MATRIX,
        "matrix",
    ),
    (
        "tsp",
        lambda c: handlers.handle_tsp(c, waypoints=[[35.7, 51.4], [35.8, 51.5]]),
        Endpoints.TSP,
        "tsp",
    ),
    (
        "map_matching",
        lambda c: handlers.handle_map_matching(c, [[35.7, 51.4], [35.8, 51.5]]),
        Endpoints.MAP_MATCHING,
        "map_matching",
    ),
    (
        "isochrone",
        lambda c: handlers.handle_isochrone(c, lat=35.7, lng=51.4, time=10),
        Endpoints.ISOCHRONE,
        "isochrone",
    ),
    (
        "traffic",
        lambda c: handlers.handle_traffic_analytics(c, lat=35.7, lng=51.4),
        Endpoints.TRAFFIC_ANALYTICS,
        "traffic",
    ),
    ("vrp", lambda c: handlers.handle_vrp_logistic(c, **VRP_ARGS), Endpoints.VRP_LOGISTIC, "vrp"),
    ("point", lambda c: handlers.handle_get_point(c, poi_hash="abc"), Endpoints.POINT, "point"),
]


@pytest.mark.parametrize(("name", "call", "path", "service"), CASES, ids=[c[0] for c in CASES])
async def test_endpoint_and_service_key(make_client, per_service_keys, name, call, path, service):
    client = make_client(_png_or_json)
    await call(client)
    (request,) = client.requests
    assert request.url.path == path
    assert request.headers["Api-Key"] == f"key-{service}"


@pytest.mark.parametrize(
    ("call", "path", "service"),
    [
        (
            lambda c: handlers.handle_static_map(
                c, lat=35.7, lng=51.4, zoom=15, width=500, height=500, map_type="day", marker="red"
            ),
            Endpoints.STATIC_MAP,
            "static",
        ),
        (
            lambda c: handlers.handle_static_map_arc(
                c, **ROUTE, width=600, height=600, map_type="standard-night", dashed=True
            ),
            Endpoints.STATIC_MAP_ARC,
            "static_arc",
        ),
    ],
    ids=["static", "static_arc"],
)
async def test_static_maps_send_key_in_query(make_client, per_service_keys, call, path, service):
    client = make_client(_png_or_json)
    result = await call(client)
    (request,) = client.requests
    assert request.url.path == path
    assert request.url.params["key"] == f"key-{service}"
    assert "Api-Key" not in request.headers
    assert type(result).__name__ in {"Image", "ToolResult"}


def test_every_service_is_covered():
    covered = {c[3] for c in CASES} | {"static", "static_arc"}
    assert covered == set(SERVICES)


async def test_direction_params(make_client, global_key):
    client = make_client()
    await handlers.handle_direction(
        client,
        **ROUTE,
        vehicle="motorcycle",
        waypoints=[[35.75, 51.45]],
        avoid_traffic_zone=True,
        bearing=90,
    )
    params = client.requests[0].url.params
    assert params["type"] == "motorcycle"
    assert params["origin"] == "35.7,51.4"
    assert params["destination"] == "35.8,51.5"
    assert params["waypoints"] == "35.75,51.45"
    assert params["avoidTrafficZone"] == "true"
    assert params["avoidOddEvenZone"] == "false"
    assert params["bearing"] == "90"


async def test_search_query_is_json(make_client, global_key):
    client = make_client()
    await handlers.handle_search(client, "کافه", 35.7, 51.4)
    q = json.loads(client.requests[0].url.params["q"])
    assert q == {"term": "کافه", "center": {"latitude": 35.7, "longitude": 51.4}}


async def test_map_matching_posts_path(make_client, global_key):
    client = make_client()
    await handlers.handle_map_matching(client, [[35.7, 51.4], [35.71, 51.41]])
    request = client.requests[0]
    assert request.method == "POST"
    assert body_of(request) == {"path": "35.7,51.4|35.71,51.41"}


async def test_vrp_posts_aliased_body(make_client, global_key):
    client = make_client()
    await handlers.handle_vrp_logistic(client, **VRP_ARGS)
    body = body_of(client.requests[0])
    assert body["vehicles"][0]["timeWindow"]["from"] == "06:00:00"
    assert body["depot"] == {"latitude": 35.7, "longitude": 51.4}


async def test_isochrone_params(make_client, global_key):
    client = make_client()
    await handlers.handle_isochrone(
        client, lat=35.7, lng=51.4, distance=2.5, polygon=True, dataset="PEDESTRIAN"
    )
    request = client.requests[0]
    assert request.url.path == "/v2/isochrone"
    params = request.url.params
    assert (params["latitude"], params["longitude"]) == ("35.7", "51.4")
    assert params["polygons"] == "true"
    assert params["distance"] == "2.5"
    assert params["dataset"] == "PEDESTRIAN"
    assert "time" not in params


async def test_tsp_params(make_client, global_key):
    client = make_client()
    await handlers.handle_tsp(
        client, waypoints=[[1, 2], [3, 4]], round_trip=False, last_is_any_point=True
    )
    params = client.requests[0].url.params
    assert params["waypoints"] == "1.0,2.0|3.0,4.0"
    assert params["roundTrip"] == "false"
    assert params["lastIsAnyPoint"] == "true"
