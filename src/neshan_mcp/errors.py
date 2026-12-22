"""Centralized API error type, hints, and the handler decorator."""

from __future__ import annotations

import functools
import json
from collections.abc import Awaitable, Callable
from typing import Any

from fastmcp.exceptions import ToolError
from pydantic import ValidationError

from neshan_mcp.utils.log import get_logger
from neshan_mcp.utils.response import trim_response

logger = get_logger("neshan_mcp.errors")

# Documented Neshan error meanings (HTTP status -> hint).
ERROR_HINTS = {
    400: "Invalid request / invalid coordinates.",
    401: "Missing or invalid Api-Key.",
    403: "Key scope mismatch: this key is not authorized for this service.",
    422: "Unprocessable input (bad parameters).",
    429: "Rate limit exceeded (per-minute or quota).",
    480: "Invalid API key, or the key is not enabled for this service.",
}


class NeshanError(Exception):
    def __init__(self, status: int | None, message: str, payload: Any = None):
        self.status = status
        self.message = message
        self.payload = payload
        super().__init__(f"[{status}] {message}")

    def as_dict(self) -> dict[str, Any]:
        return {
            "error": True,
            "status": self.status,
            "message": self.message,
            "hint": ERROR_HINTS.get(self.status or 0),
        }


def _validation_dict(message: str) -> dict[str, Any]:
    return {"error": True, "status": None, "message": message, "hint": "Invalid input."}


def _tool_error(payload: dict[str, Any]) -> ToolError:
    """Tool error the client sees with isError=true; the body stays the structured dict."""
    return ToolError(json.dumps(payload, ensure_ascii=False))


def handle_api_errors(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    """Wrap a handler so input/API errors become uniform MCP tool errors (isError=true)."""

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            result = await fn(*args, **kwargs)
        except ValidationError as e:
            first = e.errors()[0] if e.errors() else {}
            loc = ".".join(str(x) for x in first.get("loc", ()))
            msg = first.get("msg", "invalid input")
            raise _tool_error(_validation_dict(f"{loc}: {msg}" if loc else msg)) from None
        except ValueError as e:
            raise _tool_error(_validation_dict(str(e))) from None
        except NeshanError as e:
            raise _tool_error(e.as_dict()) from None
        except Exception:
            logger.exception("unhandled error in %s", fn.__name__)
            raise _tool_error(
                {
                    "error": True,
                    "status": None,
                    "message": "Internal error.",
                    "hint": "This is unexpected; see the server log and please report it.",
                }
            ) from None
        return trim_response(result)

    return wrapper
