"""MCP tool and resource definitions for the static map domain."""

from __future__ import annotations

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from neshan_mcp import handlers
from neshan_mcp.handlers.static_map import STATIC_MAP_RESOURCE_TEMPLATE, read_static_map_resource
from neshan_mcp.schemas.common import Latitude, Longitude
from neshan_mcp.schemas.geojson import OverlayInput
from neshan_mcp.schemas.static_map import StaticMapArcType, StaticMapOutput, StaticMapType
from neshan_mcp.services.client import NeshanClient


def register(mcp: FastMCP, client: NeshanClient) -> None:
    @mcp.tool(title="Static map", output_schema=StaticMapOutput.model_json_schema())
    async def neshan_static_map(
        lat: Annotated[Latitude, Field(description="Latitude of the map center.")],
        lng: Annotated[Longitude, Field(description="Longitude of the map center.")],
        zoom: Annotated[int, Field(ge=1, le=20, description="Map zoom level (1-20).")] = 15,
        width: Annotated[int, Field(ge=16, le=2048, description="Image width in pixels.")] = 500,
        height: Annotated[int, Field(ge=16, le=2048, description="Image height in pixels.")] = 500,
        map_type: Annotated[StaticMapType, Field(description='"day" or "night" style.')] = "day",
        marker: Annotated[
            str | None,
            Field(
                description='Marker color/style placed at the center (e.g. "red"), or null for '
                "none. Unrelated to per-feature styling inside geojson."
            ),
        ] = "red",
        geojson: OverlayInput | None = None,
    ):
        """Render a static PNG map image centered on a coordinate, with an optional
        center marker and/or a geojson overlay (points, lines and polygons with
        per-feature styling).

        Composes with other tools: an isochrone polygon, a route polyline decoded with
        neshan_decode_polyline, neshan_buffer rings or search coordinates can all go
        straight into geojson. The PNG comes back inline as an image, plus a
        resource_link (image_resource_uri) that re-renders the same map via
        resources/read. Each call is an upstream render request.
        """
        return await handlers.handle_static_map(
            client,
            lat=lat,
            lng=lng,
            zoom=zoom,
            width=width,
            height=height,
            map_type=map_type,
            marker=marker,
            geojson=geojson,
        )

    @mcp.resource(
        STATIC_MAP_RESOURCE_TEMPLATE,
        name="static_map_render",
        title="Rendered static map PNG",
        description="The PNG referenced by a neshan_static_map result's resource_link. Each "
        "read performs a fresh render; nothing is cached by this server.",
        mime_type="image/png",
    )
    async def static_map_render(payload: str) -> bytes:
        return await read_static_map_resource(client, payload)

    @mcp.tool(title="Static map with arc")
    async def neshan_static_map_arc(
        origin_lat: Latitude,
        origin_lng: Longitude,
        dest_lat: Latitude,
        dest_lng: Longitude,
        width: Annotated[int, Field(ge=16, le=2000)] = 600,
        height: Annotated[int, Field(ge=16, le=1200)] = 600,
        map_type: StaticMapArcType = "standard-night",
        dashed: bool = False,
        color: str | None = None,
        marker1_token: str | None = None,
        marker2_token: str | None = None,
    ):
        """Render a static map image (PNG) with a curved arc line between two points.

        Useful for visualising geographic connections, travel reports, or origin-destination
        relationships on a map without performing full routing.

        Args:
            origin_lat, origin_lng: Arc start point.
            dest_lat, dest_lng: Arc end point.
            width: Image width in pixels (16-2000).
            height: Image height in pixels (16-1200).
            map_type: 'standard-day', 'standard-night', 'bright', 'osm-bright',
                'neshan', 'dreamy', 'dreamy-gold', or 'pelak'.
            dashed: Render the arc as a dashed line.
            color: Arc colour as a hex string (e.g. '#FF0AA5'). Defaults to API default.
            marker1_token: Custom icon token for the origin marker (upload via Neshan panel).
            marker2_token: Custom icon token for the destination marker.
        """
        return await handlers.handle_static_map_arc(
            client,
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            dest_lat=dest_lat,
            dest_lng=dest_lng,
            width=width,
            height=height,
            map_type=map_type,
            dashed=dashed,
            color=color,
            marker1_token=marker1_token,
            marker2_token=marker2_token,
        )
