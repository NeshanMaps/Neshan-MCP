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
    "Tools for Iran's Neshan Maps Platform: place search, geocoding, reverse "
    "geocoding, routing (car/motorcycle/pedestrian; choose a traffic_mode of "
    "live/no_traffic/typical/historical), isochrone, distance matrix, "
    "multi-stop optimization (TSP), static map images, "
    "Neshan app deeplink generation, and traffic analytics. "
    "Search and routing results include neshan_links (android_web + ios) automatically. "
    "Traffic analytics returns a 24-hour congestion chart, an overall KPI score, "
    "and a static PNG map of the area. "
    "VRP logistic solves fleet routing problems: assigns jobs to vehicles respecting "
    "capacity, skills, and time-windows, and returns optimized routes with geometry. "
    "Point lookup fetches full details of a place (address, category, coordinates, "
    "neighbourhood) using the poiHash returned by neshan_search results. "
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
