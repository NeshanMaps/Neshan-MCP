"""Small helpers shared by the tests (fixtures live in conftest.py)."""

from __future__ import annotations

import json

import httpx

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def json_response(data, status: int = 200, **kwargs) -> httpx.Response:
    return httpx.Response(status, json=data, **kwargs)


def body_of(request: httpx.Request):
    return json.loads(request.content)
