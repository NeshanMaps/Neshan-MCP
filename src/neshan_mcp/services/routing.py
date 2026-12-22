"""Raw API wrappers for the routing domain."""

from __future__ import annotations

from typing import Any

from neshan_mcp.constants import Endpoints
from neshan_mcp.schemas.routing import (
    DirectionInput,
    HistoricalDirectionInput,
    IsochroneInput,
    MapMatchingInput,
    MatrixInput,
    TspInput,
)
from neshan_mcp.services.client import NeshanClient
from neshan_mcp.utils.coords import coord, coord_list


def _direction_params(data: DirectionInput) -> dict:
    params = {
        "type": data.vehicle,
        "origin": coord(data.origin_lat, data.origin_lng),
        "destination": coord(data.dest_lat, data.dest_lng),
        "avoidTrafficZone": str(data.avoid_traffic_zone).lower(),
        "avoidOddEvenZone": str(data.avoid_odd_even_zone).lower(),
        "alternative": str(data.alternative).lower(),
    }
    if data.waypoints:
        params["waypoints"] = coord_list(data.waypoints)
    if data.bearing is not None:
        params["bearing"] = data.bearing
    return params


async def direction(client: NeshanClient, data: DirectionInput) -> dict[str, Any]:
    return await client.get_json(
        Endpoints.DIRECTION, service="routing", params=_direction_params(data)
    )


async def direction_no_traffic(client: NeshanClient, data: DirectionInput) -> dict[str, Any]:
    params = _direction_params(data)
    params.pop("bearing", None)
    return await client.get_json(Endpoints.DIRECTION_NO_TRAFFIC, service="routing", params=params)


async def distance_matrix(client: NeshanClient, data: MatrixInput) -> dict[str, Any]:
    return await client.get_json(
        Endpoints.DISTANCE_MATRIX,
        service="matrix",
        params={
            "origins": coord_list(data.origins),
            "destinations": coord_list(data.destinations),
        },
    )


async def tsp(client: NeshanClient, data: TspInput) -> dict[str, Any]:
    return await client.get_json(
        Endpoints.TSP,
        service="tsp",
        params={
            "waypoints": coord_list(data.waypoints),
            "roundTrip": str(data.round_trip).lower(),
            "sourceIsAnyPoint": str(data.source_is_any_point).lower(),
            "lastIsAnyPoint": str(data.last_is_any_point).lower(),
        },
    )


async def map_matching(client: NeshanClient, data: MapMatchingInput) -> dict[str, Any]:
    return await client.post_json(
        Endpoints.MAP_MATCHING,
        service="map_matching",
        body={"path": coord_list(data.path_points)},
    )


async def direction_typical(client: NeshanClient, data: DirectionInput) -> dict[str, Any]:
    return await client.get_json(
        Endpoints.DIRECTION_TYPICAL, service="routing", params=_direction_params(data)
    )


async def direction_historical(
    client: NeshanClient, data: HistoricalDirectionInput
) -> dict[str, Any]:
    params = {
        "origin": coord(data.origin_lat, data.origin_lng),
        "destination": coord(data.dest_lat, data.dest_lng),
        "routingType": data.routing_type,
        "dateTime": data.date_time,
        "avoidTrafficZone": str(data.avoid_traffic_zone).lower(),
        "alternative": str(data.alternative).lower(),
    }
    return await client.get_json(
        Endpoints.DIRECTION_HISTORICAL, service="historical", params=params
    )


async def isochrone(client: NeshanClient, data: IsochroneInput) -> dict[str, Any]:
    params: dict[str, Any] = {
        "latitude": data.lat,
        "longitude": data.lng,
        "polygons": str(data.polygon).lower(),
        "denoise": data.denoise,
    }
    if data.time is not None:
        params["time"] = data.time
    if data.distance is not None:
        params["distance"] = data.distance
    if data.dataset is not None:
        params["dataset"] = data.dataset
    return await client.get_json(Endpoints.ISOCHRONE, service="isochrone", params=params)
