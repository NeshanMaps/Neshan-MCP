"""Handlers for the local GIS tools: validate, compute, shape the result."""

from __future__ import annotations

from neshan_mcp.errors import handle_api_errors
from neshan_mcp.schemas.common import Point
from neshan_mcp.schemas.gis import (
    AreaOutput,
    AreaUnit,
    BboxOutput,
    BearingOutput,
    BufferOutput,
    DecodePolylineOutput,
    DistanceOutput,
    DistanceUnit,
    NearestPointOutput,
    PointsWithinPolygonOutput,
)
from neshan_mcp.services import gis as gis_service


def _pair(p: Point) -> tuple[float, float]:
    return p.lat, p.lng


def _point(pair: tuple[float, float]) -> Point:
    return Point(lat=pair[0], lng=pair[1])


def _scale(unit: str) -> float:
    return 1000.0 if unit == "kilometers" else 1.0


@handle_api_errors
async def handle_distance(origin: Point, destination: Point, unit: DistanceUnit) -> DistanceOutput:
    meters = gis_service.haversine_m(_pair(origin), _pair(destination))
    return DistanceOutput(distance=meters / _scale(unit))


@handle_api_errors
async def handle_bearing(origin: Point, destination: Point) -> BearingOutput:
    return BearingOutput(bearing=gis_service.bearing_deg(_pair(origin), _pair(destination)))


@handle_api_errors
async def handle_nearest_point(reference: Point, points: list[Point]) -> NearestPointOutput:
    index, meters = gis_service.nearest(_pair(reference), [_pair(p) for p in points])
    return NearestPointOutput(index=index, point=points[index], distance_meters=meters)


@handle_api_errors
async def handle_points_within_polygon(
    points: list[Point], polygon: list[Point]
) -> PointsWithinPolygonOutput:
    indices = gis_service.points_within([_pair(p) for p in points], [_pair(p) for p in polygon])
    return PointsWithinPolygonOutput(points=[points[i] for i in indices], indices=indices)


@handle_api_errors
async def handle_bbox(points: list[Point]) -> BboxOutput:
    south_west, north_east = gis_service.bbox([_pair(p) for p in points])
    return BboxOutput(south_west=_point(south_west), north_east=_point(north_east))


@handle_api_errors
async def handle_area(polygon: list[Point], unit: AreaUnit) -> AreaOutput:
    square_meters = gis_service.area_m2([_pair(p) for p in polygon])
    return AreaOutput(area=square_meters / (1e6 if unit == "square_kilometers" else 1.0))


@handle_api_errors
async def handle_buffer(points: list[Point], distance: float, unit: DistanceUnit) -> BufferOutput:
    rings = gis_service.buffer([_pair(p) for p in points], distance * _scale(unit))
    return BufferOutput(rings=[[_point(p) for p in ring] for ring in rings])


@handle_api_errors
async def handle_decode_polyline(encoded: str, precision: int) -> DecodePolylineOutput:
    return DecodePolylineOutput(points=[_point(p) for p in gis_service.decode(encoded, precision)])
