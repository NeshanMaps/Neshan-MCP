"""Thin wrappers over the Neshan REST API, one module per domain (no MCP knowledge)."""

from neshan_mcp.services.client import NeshanClient

__all__ = ["NeshanClient"]
