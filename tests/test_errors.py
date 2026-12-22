"""handle_api_errors turns every failure into a ToolError (isError=true) with a JSON body."""

from __future__ import annotations

import json

import pytest
from fastmcp.exceptions import ToolError
from pydantic import BaseModel, Field

from neshan_mcp.errors import NeshanError, handle_api_errors
from neshan_mcp.utils.response import trim_response


class _Model(BaseModel):
    lat: float = Field(le=90)


def _payload(exc: ToolError) -> dict:
    return json.loads(str(exc))


async def test_success_result_is_trimmed():
    @handle_api_errors
    async def ok():
        return {"a": 1, "b": None, "c": [{"d": None, "e": 2}]}

    assert await ok() == {"a": 1, "c": [{"e": 2}]}


async def test_validation_error_names_the_field():
    @handle_api_errors
    async def bad():
        _Model(lat=200)

    with pytest.raises(ToolError) as exc:
        await bad()
    payload = _payload(exc.value)
    assert payload["error"] is True
    assert payload["message"].startswith("lat: ")
    assert payload["hint"] == "Invalid input."


async def test_value_error_message_is_kept():
    @handle_api_errors
    async def bad():
        raise ValueError("routing_type and date_time are required")

    with pytest.raises(ToolError) as exc:
        await bad()
    assert _payload(exc.value)["message"] == "routing_type and date_time are required"


@pytest.mark.parametrize(
    ("status", "hint_fragment"),
    [(401, "Api-Key"), (403, "scope"), (429, "Rate limit"), (480, "Invalid API key"), (418, None)],
)
async def test_neshan_error_carries_status_and_hint(status, hint_fragment):
    @handle_api_errors
    async def bad():
        raise NeshanError(status, "from api")

    with pytest.raises(ToolError) as exc:
        await bad()
    payload = _payload(exc.value)
    assert payload["status"] == status
    assert payload["message"] == "from api"
    if hint_fragment is None:
        assert payload["hint"] is None
    else:
        assert hint_fragment in payload["hint"]


async def test_unexpected_error_does_not_leak_details():
    @handle_api_errors
    async def bad():
        raise RuntimeError("secret internal detail")

    with pytest.raises(ToolError) as exc:
        await bad()
    assert "secret internal detail" not in str(exc.value)
    assert _payload(exc.value)["message"] == "Internal error."


async def test_non_ascii_message_is_readable():
    @handle_api_errors
    async def bad():
        raise ValueError("آدرس نامعتبر")

    with pytest.raises(ToolError) as exc:
        await bad()
    assert "آدرس نامعتبر" in str(exc.value)


def test_trim_response_keeps_falsy_non_null_values():
    data = {"zero": 0, "empty": "", "false": False, "list": [], "none": None, "nested": [None, 1]}
    assert trim_response(data) == {
        "zero": 0,
        "empty": "",
        "false": False,
        "list": [],
        "nested": [None, 1],
    }
