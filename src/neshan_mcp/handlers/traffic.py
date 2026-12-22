"""Handler for the traffic analytics domain."""

from __future__ import annotations

from fastmcp.utilities.types import Image

from neshan_mcp.errors import handle_api_errors
from neshan_mcp.schemas.traffic import TrafficAnalyticsInput
from neshan_mcp.services import traffic as traffic_service
from neshan_mcp.services.client import NeshanClient


@handle_api_errors
async def handle_traffic_analytics(client: NeshanClient, **kwargs):
    data = TrafficAnalyticsInput(**kwargs)
    result = await traffic_service.traffic_analytics(client, data)

    map_url = result.get("staticMapUrl")
    if not map_url:
        return result
    png = await traffic_service.traffic_analytics_map(client, map_url)
    # A list becomes separate content blocks: the JSON data, then a real image block.
    # (An Image nested inside the dict would be serialized as a plain string.)
    return [result, Image(data=png, format="png")]
