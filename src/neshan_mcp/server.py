"""Build the FastMCP server and run it over stdio (the `neshan-mcp` entry point)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastmcp import FastMCP

from neshan_mcp import __version__
from neshan_mcp.auth import configured_services
from neshan_mcp.constants import DEFAULT_KEY_ENV, service_key_env
from neshan_mcp.services.client import NeshanClient
from neshan_mcp.tools import register_all
from neshan_mcp.utils.log import configure_logging, get_logger

logger = get_logger("neshan_mcp")

INSTRUCTIONS = (
    "Tools for Iran's Neshan Maps Platform. Network tools: place search, geocoding, "
    "reverse geocoding, place details by poi_hash, routing (car/motorcycle/pedestrian; "
    "traffic_mode live/no_traffic/typical/historical), distance matrix, multi-stop "
    "optimization (TSP), map matching, isochrone, static map images (with a GeoJSON "
    "overlay), traffic analytics and fleet routing (VRP). Local tools that cost nothing "
    "and need no network: distance, bearing, nearest point, points within polygon, "
    "bounding box, area, buffer, polyline decoding, interactive map HTML and Neshan "
    "deeplinks; prefer them when they can answer the question. Results are compact by "
    "default: routing and isochrone tools drop bulky geometry unless response_detail is "
    "'full'. When is_ambiguous is true, several candidates came back: don't silently pick "
    "the first. Search, geocoding and routing results include neshan_links (android_web, "
    "ios). Valid search layer slugs are in the neshan://search/layers resource. "
    "Coordinates are (lat, lng) in decimal degrees."
)


def create_server() -> FastMCP:
    client = NeshanClient()

    @asynccontextmanager
    async def lifespan(_server: FastMCP):
        try:
            yield
        finally:
            await client.aclose()

    mcp = FastMCP(
        name="neshan-mcp", version=__version__, instructions=INSTRUCTIONS, lifespan=lifespan
    )
    register_all(mcp, client)
    return mcp


def main() -> None:
    configure_logging()
    missing = [s for s, source in configured_services().items() if source == "missing"]
    if missing:
        logger.warning(
            "No API key for: %s. Set %s (all services) or %s per service.",
            ", ".join(missing),
            DEFAULT_KEY_ENV,
            service_key_env("<service>"),
        )
    logger.info("Starting Neshan MCP (stdio)")
    create_server().run(transport="stdio", show_banner=False)
