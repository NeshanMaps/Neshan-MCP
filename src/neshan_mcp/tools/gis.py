"""MCP tool definitions for the local GIS tools (no network, no API key)."""

from __future__ import annotations

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from neshan_mcp import handlers
from neshan_mcp.schemas.common import Point
from neshan_mcp.schemas.gis import (
    LOCAL_COMPUTATION_NOTE,
    MAX_ENCODED_POLYLINE_LENGTH,
    MAX_LINE_POINTS,
    MAX_POINTS,
    MAX_POLYGON_VERTICES,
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
from neshan_mcp.services.client import NeshanClient

Points = Annotated[
    list[Point], Field(min_length=1, max_length=MAX_POINTS, description="Candidate points.")
]
PolygonRing = Annotated[
    list[Point],
    Field(
        min_length=3,
        max_length=MAX_POLYGON_VERTICES,
        description="Polygon vertices in order; the ring is closed automatically if the last "
        "point doesn't repeat the first.",
    ),
]
LOCAL = {"readOnlyHint": True, "openWorldHint": False}


def _describe(text: str) -> str:
    return f"{text} {LOCAL_COMPUTATION_NOTE}"


Unit = Annotated[DistanceUnit, Field(description="Unit of the distance. Defaults to meters.")]


def register(mcp: FastMCP, client: NeshanClient) -> None:
    @mcp.tool(
        title="Distance",
        description=_describe(
            "Compute the straight-line (great-circle) distance between two points. For road "
            "distance or travel time use neshan_direction."
        ),
        annotations=LOCAL,
    )
    async def neshan_distance(
        origin: Annotated[Point, Field(description="Starting point.")],
        destination: Annotated[Point, Field(description="Destination point.")],
        unit: Unit = "meters",
    ) -> DistanceOutput:
        return await handlers.handle_distance(origin, destination, unit)

    @mcp.tool(
        title="Bearing",
        description=_describe("Compute the compass bearing from one point to another."),
        annotations=LOCAL,
    )
    async def neshan_bearing(
        origin: Annotated[Point, Field(description="Starting point.")],
        destination: Annotated[Point, Field(description="Destination point.")],
    ) -> BearingOutput:
        return await handlers.handle_bearing(origin, destination)

    @mcp.tool(
        title="Nearest point",
        description=_describe(
            "Find the closest point to a reference point among candidates (straight-line "
            "distance). For road distance use neshan_distance_matrix."
        ),
        annotations=LOCAL,
    )
    async def neshan_nearest_point(
        reference: Annotated[Point, Field(description="The point to measure distance from.")],
        points: Points,
    ) -> NearestPointOutput:
        return await handlers.handle_nearest_point(reference, points)

    @mcp.tool(
        title="Points within polygon",
        description=_describe(
            "Filter a list of points down to those inside a polygon (points on its edge count as "
            "inside). Composes with neshan_buffer rings and isochrone polygons."
        ),
        annotations=LOCAL,
    )
    async def neshan_points_within_polygon(
        points: Points, polygon: PolygonRing
    ) -> PointsWithinPolygonOutput:
        return await handlers.handle_points_within_polygon(points, polygon)

    @mcp.tool(
        title="Bounding box",
        description=_describe(
            "Compute the bounding box enclosing a set of points, e.g. for neshan_search's sw/ne "
            "bounds."
        ),
        annotations=LOCAL,
    )
    async def neshan_bbox(
        points: Annotated[
            list[Point],
            Field(min_length=1, max_length=MAX_POINTS, description="Points to enclose."),
        ],
    ) -> BboxOutput:
        return await handlers.handle_bbox(points)

    @mcp.tool(
        title="Area",
        description=_describe("Compute the geodesic area enclosed by a polygon."),
        annotations=LOCAL,
    )
    async def neshan_area(
        polygon: PolygonRing,
        unit: Annotated[
            AreaUnit, Field(description="Unit of the area. Defaults to square_meters.")
        ] = "square_meters",
    ) -> AreaOutput:
        return await handlers.handle_area(polygon, unit)

    @mcp.tool(
        title="Buffer",
        description=_describe(
            "Build a corridor polygon at a fixed distance around a point or a line."
        ),
        annotations=LOCAL,
    )
    async def neshan_buffer(
        points: Annotated[
            list[Point],
            Field(
                min_length=1,
                max_length=MAX_LINE_POINTS,
                description="One point to buffer a point, or two or more for a line, in order.",
            ),
        ],
        distance: Annotated[float, Field(gt=0, description="Buffer radius, in `unit`.")],
        unit: Unit = "meters",
    ) -> BufferOutput:
        return await handlers.handle_buffer(points, distance, unit)

    @mcp.tool(
        title="Decode polyline",
        description=_describe(
            "Decode an encoded polyline into a list of lat/lng points, e.g. to feed a route into "
            "neshan_static_map's geojson or neshan_points_within_polygon."
        ),
        annotations=LOCAL,
    )
    async def neshan_decode_polyline(
        encoded: Annotated[
            str,
            Field(
                min_length=1,
                max_length=MAX_ENCODED_POLYLINE_LENGTH,
                description="An encoded polyline (Google/Neshan algorithm), e.g. the "
                'overview_polyline of neshan_direction with response_detail "full".',
            ),
        ],
        precision: Annotated[
            int,
            Field(ge=1, le=10, description="Decimal places it was encoded with. Defaults to 5."),
        ] = 5,
    ) -> DecodePolylineOutput:
        return await handlers.handle_decode_polyline(encoded, precision)
