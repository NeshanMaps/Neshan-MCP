"""Input caps and output schemas for the local GIS tools."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from neshan_mcp.schemas.common import OutputModel, Point

# Caps on input size so one request can't lock up the server with a heavy computation.
MAX_POINTS = 500
MAX_POLYGON_VERTICES = 1000
MAX_LINE_POINTS = 500
MAX_ENCODED_POLYLINE_LENGTH = 20_000

LOCAL_COMPUTATION_NOTE = (
    "This is a local, network-free calculation with no API cost or latency: prefer it over a "
    "network-backed tool whenever it can answer the question."
)

DistanceUnit = Literal["meters", "kilometers"]
AreaUnit = Literal["square_meters", "square_kilometers"]


class DistanceOutput(OutputModel):
    distance: float = Field(description="Great-circle distance between the two points, in `unit`.")


class BearingOutput(OutputModel):
    bearing: float = Field(
        description="Initial bearing in degrees, -180 to 180, positive clockwise from north."
    )


class NearestPointOutput(OutputModel):
    index: int = Field(description="Index of the nearest point within the input `points` list.")
    point: Point = Field(description="The nearest point itself.")
    distance_meters: float = Field(description="Distance from `reference` to it, in meters.")


class PointsWithinPolygonOutput(OutputModel):
    points: list[Point] = Field(description="The input points that fall within the polygon.")
    indices: list[int] = Field(description="Their positions in the input `points` list.")


class BboxOutput(OutputModel):
    south_west: Point = Field(description="South-west (min lat, min lng) corner.")
    north_east: Point = Field(description="North-east (max lat, max lng) corner.")


class AreaOutput(OutputModel):
    area: float = Field(description="Geodesic area of the polygon, in `unit`.")


class BufferOutput(OutputModel):
    rings: list[list[Point]] = Field(
        description="Closed lat/lng loops of the buffered polygon: outer ring(s) and any holes. "
        "Can be passed to neshan_static_map's geojson as Polygon coordinates."
    )


class DecodePolylineOutput(OutputModel):
    points: list[Point] = Field(description="Decoded coordinates, in order.")
