"""Raw API wrapper for the VRP logistic domain."""

from __future__ import annotations

from typing import Any

from neshan_mcp.constants import Endpoints
from neshan_mcp.schemas.vrp import VRPInput
from neshan_mcp.services.client import NeshanClient


async def vrp_logistic(client: NeshanClient, data: VRPInput) -> dict[str, Any]:
    return await client.post_json(
        Endpoints.VRP_LOGISTIC,
        service="vrp",
        body=data.model_dump(by_alias=True, exclude_none=True),
    )
