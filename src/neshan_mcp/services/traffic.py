"""Raw API wrapper for the traffic analytics domain."""

from __future__ import annotations

from typing import Any

from neshan_mcp.constants import Endpoints
from neshan_mcp.schemas.traffic import TrafficAnalyticsInput
from neshan_mcp.services.client import NeshanClient


async def traffic_analytics(client: NeshanClient, data: TrafficAnalyticsInput) -> dict[str, Any]:
    return await client.get_json(
        Endpoints.TRAFFIC_ANALYTICS,
        service="traffic",
        params={"latitude": data.lat, "longitude": data.lng},
    )


async def traffic_analytics_map(client: NeshanClient, url: str) -> bytes:
    """Fetch the static traffic map PNG from the signed URL returned by traffic_analytics.

    The URL is always under the same base URL; strip the scheme+host to get the path.
    """
    from urllib.parse import urlparse

    path = urlparse(url).path
    return await client.get_bytes(path, service="traffic")
