"""MCP tool definitions for the search domain."""

from __future__ import annotations

import json
from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from neshan_mcp import handlers
from neshan_mcp.handlers.search import MAX_SEARCH_RESULTS
from neshan_mcp.schemas.common import Latitude, Longitude
from neshan_mcp.schemas.search import (
    GeocodeOutput,
    ReverseGeocodeOutput,
    SearchLayersOutput,
    SearchOutput,
)
from neshan_mcp.search_layers import SEARCH_LAYERS_RESOURCE_URI
from neshan_mcp.services.client import NeshanClient

BOUND_NOTE = "Give sw_lat, sw_lng, ne_lat and ne_lng together, or none of them."


def register(mcp: FastMCP, client: NeshanClient) -> None:
    @mcp.tool(title="Search")
    async def neshan_search(
        term: Annotated[
            str, Field(min_length=1, description="Free-text term: place name, category, address...")
        ],
        lat: Annotated[Latitude, Field(description="Latitude of the search center.")],
        lng: Annotated[Longitude, Field(description="Longitude of the search center.")],
        sw_lat: Annotated[
            Latitude | None,
            Field(description=f"South-west latitude of a bounding box. {BOUND_NOTE}"),
        ] = None,
        sw_lng: Annotated[
            Longitude | None, Field(description="South-west longitude of a bounding box.")
        ] = None,
        ne_lat: Annotated[
            Latitude | None, Field(description="North-east latitude of a bounding box.")
        ] = None,
        ne_lng: Annotated[
            Longitude | None, Field(description="North-east longitude of a bounding box.")
        ] = None,
        layer_slug: Annotated[
            str | None,
            Field(
                description='Restrict results to one category/layer (e.g. "park"). See the '
                f'"{SEARCH_LAYERS_RESOURCE_URI}" resource (or neshan_list_search_layers, for '
                "clients without resource support) for the valid values."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                ge=1,
                le=MAX_SEARCH_RESULTS,
                description=f"Maximum number of results. Defaults to 10, capped at "
                f"{MAX_SEARCH_RESULTS}.",
            ),
        ] = 10,
    ) -> SearchOutput:
        """Find places, POIs or addresses in Iran near a coordinate by free-text term
        (Persian or English), returning ranked candidates with Neshan deeplinks.

        Use this for "find X near Y" queries. Prefer neshan_geocode when you already
        have a specific postal-style address and just need its coordinates; prefer
        neshan_reverse_geocode when you have coordinates and want the address there.
        Each call is a network request: do not call it repeatedly to page past
        `limit`.

        Only items with verified_details_available true carry a poi_hash; pass it to
        neshan_get_point_by_hash for confirmed details (phone, website, category).
        That call is expensive, so use it only for the few candidates you need.
        Items with verified_details_available false are unverified, not closed: never
        drop them. For a question like "which cafes are open at 8am", answer e.g.
        "3 confirmed open; 12 more have no hours data and may also be open."
        """
        return await handlers.handle_search(
            client,
            term,
            lat,
            lng,
            sw_lat=sw_lat,
            sw_lng=sw_lng,
            ne_lat=ne_lat,
            ne_lng=ne_lng,
            layer_slug=layer_slug,
            limit=limit,
        )

    @mcp.tool(title="Reverse geocode")
    async def neshan_reverse_geocode(lat: Latitude, lng: Longitude) -> ReverseGeocodeOutput:
        """Convert a known coordinate into a human-readable Persian address (street,
        neighbourhood, city, province, traffic-zone flags...), plus a Neshan deeplink.

        Use this only when you already have coordinates. For a text address to
        coordinates use neshan_geocode; to find nearby places by name or category use
        neshan_search.
        """
        return await handlers.handle_reverse_geocode(client, lat, lng)

    @mcp.tool(title="Geocode")
    async def neshan_geocode(
        address: Annotated[
            str, Field(min_length=1, description="The address text (street, landmark, etc.).")
        ],
    ) -> GeocodeOutput:
        """Convert a free-text Persian address into ranked coordinate candidates.

        Cheaper than neshan_geocode_plus: prefer this by default. Switch to
        neshan_geocode_plus when the address includes a plaque (پلاک) number or names a
        point of interest, or when you can scope it by city, province, a bias point or
        an extent. For free-text place/POI search use neshan_search; for coordinates to
        address use neshan_reverse_geocode.
        """
        return await handlers.handle_geocode(client, address)

    @mcp.tool(title="Geocode (plus)")
    async def neshan_geocode_plus(
        address: Annotated[
            str, Field(min_length=1, description="The address text to resolve to coordinates.")
        ],
        city: Annotated[str | None, Field(description="City to scope the lookup to.")] = None,
        province: Annotated[
            str | None, Field(description="Province to scope the lookup to.")
        ] = None,
        bias_lat: Annotated[
            Latitude | None,
            Field(
                description="Latitude to bias results towards. Give with bias_lng, or not at all."
            ),
        ] = None,
        bias_lng: Annotated[
            Longitude | None, Field(description="Longitude to bias results towards.")
        ] = None,
        sw_lat: Annotated[
            Latitude | None,
            Field(
                description=f"South-west latitude of an extent to constrain results. {BOUND_NOTE}"
            ),
        ] = None,
        sw_lng: Annotated[Longitude | None, Field(description="South-west longitude.")] = None,
        ne_lat: Annotated[Latitude | None, Field(description="North-east latitude.")] = None,
        ne_lng: Annotated[Longitude | None, Field(description="North-east longitude.")] = None,
    ) -> GeocodeOutput:
        """Convert an address into ranked coordinate candidates via Neshan's
        Geocoding-Plus endpoint, which also resolves plaque (پلاک) numbers and named
        points of interest.

        More expensive than neshan_geocode, so use it when plaque/POI resolution is
        needed or when you can pass city, province, a bias location and/or an extent:
        all of them improve accuracy.
        """
        return await handlers.handle_geocode_plus(
            client,
            address=address,
            city=city,
            province=province,
            bias_lat=bias_lat,
            bias_lng=bias_lng,
            sw_lat=sw_lat,
            sw_lng=sw_lng,
            ne_lat=ne_lat,
            ne_lng=ne_lng,
        )

    @mcp.resource(
        SEARCH_LAYERS_RESOURCE_URI,
        name="search_layers",
        title="Neshan search layer slugs",
        description="Versioned catalog of valid layer_slug values for neshan_search, with "
        "Persian and English titles.",
        mime_type="application/json",
    )
    def search_layers() -> str:
        return json.dumps(handlers.list_search_layers().model_dump(), ensure_ascii=False)

    @mcp.tool(title="List search layers")
    async def neshan_list_search_layers() -> SearchLayersOutput:
        """Return the versioned catalog of valid layer_slug values for neshan_search,
        the same content as the "neshan://search/layers" resource.

        Use this only if your client does not support MCP resources; otherwise read
        the resource directly.
        """
        return handlers.list_search_layers()
