"""Local GIS computations: no network, no MCP knowledge.

Distances use the haversine formula on a sphere of radius EARTH_RADIUS_M and the
area uses the spherical-excess ring formula on the WGS84 equatorial radius, the
same models turf.js uses, so results match the platform-mcp reference. Buffering
projects onto a local azimuthal-equidistant plane, buffers there with shapely,
and projects back.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.geometry import Point as ShapelyPoint

from neshan_mcp.utils.polyline import decode_polyline as _decode

EARTH_RADIUS_M = 6_371_008.8  # mean radius, as turf
WGS84_EQUATORIAL_RADIUS_M = 6_378_137.0  # used by turf's area()
MAX_DECODED_POINTS = 5000
_BUFFER_SEGMENTS = 16  # per quarter circle

LatLng = tuple[float, float]


def haversine_m(a: LatLng, b: LatLng) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def bearing_deg(a: LatLng, b: LatLng) -> float:
    """Initial bearing from a to b, in degrees within [-180, 180], clockwise from north."""
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    y = math.sin(lng2 - lng1) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(lng2 - lng1)
    return math.degrees(math.atan2(y, x))


def nearest(reference: LatLng, points: Sequence[LatLng]) -> tuple[int, float]:
    """Return (index, distance in meters) of the point closest to reference."""
    distances = [haversine_m(reference, p) for p in points]
    index = min(range(len(points)), key=distances.__getitem__)
    return index, distances[index]


def close_ring(ring: Sequence[LatLng]) -> list[LatLng]:
    if len(ring) < 3:
        raise ValueError("polygon must contain at least 3 coordinates.")
    ring = list(ring)
    return ring if ring[0] == ring[-1] else [*ring, ring[0]]


def points_within(points: Sequence[LatLng], ring: Sequence[LatLng]) -> list[int]:
    """Indices of the points inside the polygon; points on its boundary count as inside."""
    polygon = Polygon([(lng, lat) for lat, lng in close_ring(ring)])
    return [i for i, (lat, lng) in enumerate(points) if polygon.covers(ShapelyPoint(lng, lat))]


def bbox(points: Sequence[LatLng]) -> tuple[LatLng, LatLng]:
    lats = [p[0] for p in points]
    lngs = [p[1] for p in points]
    return (min(lats), min(lngs)), (max(lats), max(lngs))


def area_m2(ring: Sequence[LatLng]) -> float:
    """Geodesic polygon area (spherical excess), the formula turf's area() uses."""
    coords = close_ring(ring)[:-1]
    n = len(coords)
    total = 0.0
    for i in range(n):
        lower, middle, upper = coords[i], coords[(i + 1) % n], coords[(i + 2) % n]
        total += (math.radians(upper[1]) - math.radians(lower[1])) * math.sin(
            math.radians(middle[0])
        )
    return abs(total * WGS84_EQUATORIAL_RADIUS_M**2 / 2)


def _project(center: LatLng, p: LatLng) -> tuple[float, float]:
    """Azimuthal-equidistant projection around center, in meters (x east, y north)."""
    distance = haversine_m(center, p)
    if distance == 0:
        return 0.0, 0.0
    theta = math.radians(bearing_deg(center, p))
    return distance * math.sin(theta), distance * math.cos(theta)


def _unproject(center: LatLng, x: float, y: float) -> LatLng:
    lat1, lng1 = map(math.radians, center)
    delta = math.hypot(x, y) / EARTH_RADIUS_M
    theta = math.atan2(x, y)
    lat2 = math.asin(
        math.sin(lat1) * math.cos(delta) + math.cos(lat1) * math.sin(delta) * math.cos(theta)
    )
    lng2 = lng1 + math.atan2(
        math.sin(theta) * math.sin(delta) * math.cos(lat1),
        math.cos(delta) - math.sin(lat1) * math.sin(lat2),
    )
    return math.degrees(lat2), (math.degrees(lng2) + 540) % 360 - 180


def buffer(points: Sequence[LatLng], distance_m: float) -> list[list[LatLng]]:
    """Buffer a point (one item) or a line (two or more) by distance_m.

    Returns every ring of the result as closed lat/lng loops: outer rings first
    for each polygon, followed by its holes.
    """
    center = (
        sum(p[0] for p in points) / len(points),
        sum(p[1] for p in points) / len(points),
    )
    planar = [_project(center, p) for p in points]
    shape = ShapelyPoint(planar[0]) if len(planar) == 1 else LineString(planar)
    result = shape.buffer(distance_m, quad_segs=_BUFFER_SEGMENTS)
    polygons = list(result.geoms) if isinstance(result, MultiPolygon) else [result]
    rings: list[list[LatLng]] = []
    for polygon in polygons:
        for ring in (polygon.exterior, *polygon.interiors):
            rings.append([_unproject(center, x, y) for x, y in ring.coords])
    return rings


def decode(encoded: str, precision: int = 5) -> list[LatLng]:
    try:
        points = _decode(encoded, precision)
    except ValueError as exc:
        raise ValueError(f"encoded is not a valid polyline string: {exc}.") from None
    if len(points) > MAX_DECODED_POINTS:
        raise ValueError(
            f"Decoded polyline has {len(points)} points, exceeding the maximum of "
            f"{MAX_DECODED_POINTS}."
        )
    return points
