"""Handler for the VRP logistic domain."""

from __future__ import annotations

from typing import Any

from neshan_mcp.errors import handle_api_errors
from neshan_mcp.schemas.vrp import VRPInput
from neshan_mcp.services import vrp as vrp_service
from neshan_mcp.services.client import NeshanClient


@handle_api_errors
async def handle_vrp_logistic(client: NeshanClient, **kwargs) -> dict[str, Any]:
    return await vrp_service.vrp_logistic(client, VRPInput(**kwargs))
