"""MCP tool definitions for the point domain."""

from __future__ import annotations

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from neshan_mcp import handlers
from neshan_mcp.schemas.point import PlaceDetailsOutput
from neshan_mcp.services.client import NeshanClient


def register(mcp: FastMCP, client: NeshanClient) -> None:
    @mcp.tool(title="Place details")
    async def neshan_get_point_by_hash(
        hash: Annotated[str, Field(min_length=1, max_length=512)],  # noqa: A002 - public arg name
    ) -> PlaceDetailsOutput:
        """Fetch the detail record of one place: name, address, phone number,
        website, category, coordinates, social links and Neshan deeplinks.

        Takes the poi_hash of a neshan_search result, so call neshan_search first;
        only results with verified_details_available true carry one. Fields the
        place has no value for are omitted. Each call is a network request for one
        place and is relatively expensive: use it for the specific candidates you
        need confirmed details on, not for every search result.

        Args:
            hash: The poi_hash of a neshan_search result, exactly as returned.
        """
        return await handlers.handle_get_point(client, hash)
