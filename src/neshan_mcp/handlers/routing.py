"""Handlers for the routing domain."""

from __future__ import annotations

from typing import Any, Literal

from neshan_mcp.errors import handle_api_errors
from neshan_mcp.schemas.common import ResponseDetail
from neshan_mcp.schemas.routing import (
    DirectionInput,
    DirectionOutput,
    DistanceMatrixOutput,
    HistoricalDirectionInput,
    IsochroneInput,
    MapMatchingInput,
    MapMatchingOutput,
    MatrixInput,
    Route,
    SnappedPoint,
    TspInput,
    TspOutput,
    TspStop,
)
from neshan_mcp.services import routing as routing_service
from neshan_mcp.services.client import NeshanClient
from neshan_mcp.utils.deeplinks import routing_links
from neshan_mcp.utils.geometry import trim_bulky_geometry

TrafficMode = Literal["live", "no_traffic", "typical", "historical"]

_DIRECTION_SERVICE = {
    "live": routing_service.direction,
    "no_traffic": routing_service.direction_no_traffic,
    "typical": routing_service.direction_typical,
}


def _polyline_of(route: dict[str, Any]) -> str | None:
    raw = route.get("overview_polyline")
    return raw if isinstance(raw, str) else (raw or {}).get("points")


def _leg_total(legs: list[dict[str, Any]], key: str) -> tuple[float | None, str | None]:
    values = [leg[key]["value"] for leg in legs if (leg.get(key) or {}).get("value") is not None]
    total = sum(values) if values else None
    # Per-leg text strings can't be summed, so text is kept only for a single leg.
    text = (legs[0].get(key) or {}).get("text") if len(legs) == 1 else None
    return total, text


def _project_route(route: dict[str, Any], detail: ResponseDetail) -> Route:
    legs = [leg for leg in route.get("legs") or [] if isinstance(leg, dict)]
    distance, distance_text = _leg_total(legs, "distance")
    duration, duration_text = _leg_total(legs, "duration")
    return Route(
        distance_value=distance,
        distance_text=distance_text,
        duration_value=duration,
        duration_text=duration_text,
        overview_polyline=_polyline_of(route) if detail == "full" else None,
    )


def project_direction(
    raw: dict[str, Any], detail: ResponseDetail, links: dict[str, str]
) -> DirectionOutput:
    routes = [r for r in raw.get("routes") or [] if isinstance(r, dict)]
    projected = [_project_route(route, detail) for route in routes]
    first = projected[0] if projected else Route()
    return DirectionOutput(
        **first.model_dump(),
        alternative_routes=projected[1:] or None,
        is_ambiguous=len(projected) > 1,
        neshan_links=links,
    )


@handle_api_errors
async def handle_direction(
    client: NeshanClient,
    *,
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    traffic_mode: TrafficMode = "live",
    vehicle: str = "car",
    waypoints: list[list[float]] | None = None,
    avoid_traffic_zone: bool = False,
    avoid_odd_even_zone: bool = False,
    alternative: bool = False,
    bearing: int | None = None,
    routing_type: str | None = None,
    date_time: str | None = None,
    response_detail: ResponseDetail = "compact",
) -> DirectionOutput:
    if traffic_mode == "historical":
        if vehicle != "car" or waypoints or avoid_odd_even_zone or bearing is not None:
            raise ValueError(
                "vehicle (other than 'car'), waypoints, avoid_odd_even_zone, and bearing "
                "are not supported when traffic_mode='historical'"
            )
        if routing_type is None or date_time is None:
            raise ValueError(
                "routing_type and date_time are required when traffic_mode='historical'"
            )
        data = HistoricalDirectionInput(
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            dest_lat=dest_lat,
            dest_lng=dest_lng,
            routing_type=routing_type,
            date_time=date_time,
            avoid_traffic_zone=avoid_traffic_zone,
            alternative=alternative,
        )
        raw = await routing_service.direction_historical(client, data)
        links = routing_links(data.origin_lat, data.origin_lng, data.dest_lat, data.dest_lng)
        return project_direction(raw, response_detail, links)

    if routing_type is not None or date_time is not None:
        raise ValueError("routing_type and date_time only apply when traffic_mode='historical'")
    if traffic_mode == "no_traffic" and bearing is not None:
        raise ValueError("'bearing' is not supported when traffic_mode='no_traffic'")

    data = DirectionInput(
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        dest_lat=dest_lat,
        dest_lng=dest_lng,
        vehicle=vehicle,
        waypoints=waypoints,
        avoid_traffic_zone=avoid_traffic_zone,
        avoid_odd_even_zone=avoid_odd_even_zone,
        alternative=alternative,
        bearing=bearing,
    )
    raw = await _DIRECTION_SERVICE[traffic_mode](client, data)
    links = routing_links(
        data.origin_lat, data.origin_lng, data.dest_lat, data.dest_lng, data.vehicle
    )
    return project_direction(raw, response_detail, links)


@handle_api_errors
async def handle_distance_matrix(
    client: NeshanClient, origins: list[list[float]], destinations: list[list[float]]
) -> DistanceMatrixOutput:
    raw = await routing_service.distance_matrix(
        client, MatrixInput(origins=origins, destinations=destinations)
    )
    distances, durations, statuses = [], [], []
    for row in raw.get("rows") or []:
        elements = [e for e in (row or {}).get("elements") or [] if isinstance(e, dict)]
        distances.append([(e.get("distance") or {}).get("value") for e in elements])
        durations.append([(e.get("duration") or {}).get("value") for e in elements])
        statuses.append([e.get("status") for e in elements])
    return DistanceMatrixOutput(distances=distances, durations=durations, statuses=statuses)


@handle_api_errors
async def handle_tsp(client: NeshanClient, **kwargs) -> TspOutput:
    raw = await routing_service.tsp(client, TspInput(**kwargs))
    # Stops come in optimized order, each with its input index and road-snapped
    # [lat, lng]. A stop missing either is dropped rather than guessed at.
    stops = []
    for point in raw.get("points") or []:
        if not isinstance(point, dict):
            continue
        location = point.get("location") or []
        if point.get("index") is None or len(location) < 2:
            continue
        stops.append(
            TspStop(
                index=point["index"],
                lat=location[0],
                lng=location[1],
                name=point.get("name") or None,
            )
        )
    return TspOutput(order=[stop.index for stop in stops], stops=stops)


@handle_api_errors
async def handle_map_matching(
    client: NeshanClient,
    path_points: list[list[float]],
    response_detail: ResponseDetail = "compact",
) -> MapMatchingOutput:
    raw = await routing_service.map_matching(client, MapMatchingInput(path_points=path_points))
    snapped = []
    for point in raw.get("snappedPoints") or []:
        location = (point or {}).get("location") or {}
        lat, lng = location.get("latitude"), location.get("longitude")
        if lat is None or lng is None or point.get("originalIndex") is None:
            continue
        snapped.append(SnappedPoint(lat=lat, lng=lng, original_index=point["originalIndex"]))
    return MapMatchingOutput(
        snapped_points=snapped,
        matched_polyline=raw.get("geometry") if response_detail == "full" else None,
    )


@handle_api_errors
async def handle_isochrone(
    client: NeshanClient, response_detail: ResponseDetail = "compact", **kwargs
) -> dict[str, Any]:
    raw = await routing_service.isochrone(client, IsochroneInput(**kwargs))
    return trim_bulky_geometry(raw) if response_detail == "compact" else raw
