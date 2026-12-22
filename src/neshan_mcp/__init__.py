"""MCP server for the Neshan Maps Platform."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("neshan-mcp")
except PackageNotFoundError:  # running from a source tree that isn't installed
    __version__ = "0.0.0"

__all__ = ["__version__"]
