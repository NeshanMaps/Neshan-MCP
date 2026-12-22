"""stdio entry point (for AI assistants like Claude Desktop / Cursor)."""

from __future__ import annotations

from .auth import configured_services
from .constants import DEFAULT_KEY_ENV, service_key_env
from .createServer import create_server
from .utils import configure_logging, get_logger

configure_logging()
logger = get_logger("neshan_mcp")


def main() -> None:
    missing = [s for s, src in configured_services().items() if src == "missing"]
    if missing:
        logger.warning(
            "No API key for: %s. Set %s (all services) or %s per service.",
            ", ".join(missing),
            DEFAULT_KEY_ENV,
            service_key_env("<service>"),
        )
    logger.info("Starting Neshan MCP (stdio)")
    create_server().run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
