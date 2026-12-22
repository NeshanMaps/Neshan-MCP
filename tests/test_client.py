"""NeshanClient: key injection, param cleanup, retries and error mapping."""

from __future__ import annotations

import httpx
import pytest

from neshan_mcp.config import settings
from neshan_mcp.errors import NeshanError
from tests.helpers import PNG, json_response


async def test_missing_key_raises_before_any_request(make_client):
    client = make_client()
    with pytest.raises(NeshanError) as exc:
        await client.get_json("/v3/search", service="search", params={})
    assert "NESHAN_KEY_SEARCH" in exc.value.message
    assert "NESHAN_API_KEY" in exc.value.message
    assert client.requests == []


async def test_key_sent_in_header_and_none_params_dropped(make_client, global_key):
    client = make_client(lambda r: json_response({"items": []}))
    result = await client.get_json("/v3/search", service="search", params={"a": 1, "b": None})
    assert result == {"items": []}
    (request,) = client.requests
    assert request.headers["Api-Key"] == global_key
    assert request.headers["Accept"] == "application/json"
    assert dict(request.url.params) == {"a": "1"}
    assert "key" not in request.url.params


async def test_per_service_key_is_the_one_sent(make_client, monkeypatch, global_key):
    monkeypatch.setenv("NESHAN_KEY_MATRIX", "matrix-key")
    client = make_client()
    await client.get_json("/v1/distance-matrix", service="matrix", params={})
    await client.get_json("/v3/trip", service="tsp", params={})
    assert [r.headers["Api-Key"] for r in client.requests] == ["matrix-key", global_key]


async def test_query_key_mode_puts_key_in_url_not_header(make_client, global_key):
    client = make_client(lambda r: httpx.Response(200, content=PNG))
    data = await client.get_bytes_with_query_key("/v5/static", service="static", params={"zoom": 3})
    assert data == PNG
    (request,) = client.requests
    assert request.url.params["key"] == global_key
    assert "Api-Key" not in request.headers


async def test_post_json_sends_body(make_client, global_key):
    client = make_client(lambda r: json_response({"routes": []}))
    await client.post_json("/vrp/logistic", service="vrp", body={"jobs": [1]})
    (request,) = client.requests
    assert request.method == "POST"
    assert request.read() == b'{"jobs":[1]}'


async def test_retries_5xx_then_succeeds(make_client, global_key, sleeps):
    responses = iter([httpx.Response(502), httpx.Response(503), json_response({"ok": 1})])
    client = make_client(lambda r: next(responses))
    assert await client.get_json("/x", service="search", params={}) == {"ok": 1}
    assert len(client.requests) == 3
    assert sleeps == [0.4, 0.8]


async def test_5xx_after_last_retry_is_an_error(make_client, global_key):
    client = make_client(lambda r: json_response({"message": "down"}, status=500))
    with pytest.raises(NeshanError) as exc:
        await client.get_json("/x", service="search", params={})
    assert exc.value.status == 500
    assert exc.value.message == "down"
    assert len(client.requests) == settings.max_retries + 1


async def test_429_uses_retry_after_capped(make_client, global_key, sleeps):
    responses = iter(
        [
            httpx.Response(429, headers={"Retry-After": "2"}),
            httpx.Response(429, headers={"Retry-After": "120"}),
            json_response({"ok": 1}),
        ]
    )
    client = make_client(lambda r: next(responses))
    await client.get_json("/x", service="search", params={})
    assert sleeps == [2.0, 5.0]


async def test_429_without_retry_after_uses_default_backoff(make_client, global_key, sleeps):
    responses = iter(
        [httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2026"}), json_response({})]
    )
    client = make_client(lambda r: next(responses))
    await client.get_json("/x", service="search", params={})
    assert sleeps == [0.8]


@pytest.mark.parametrize("status", [400, 401, 403, 404, 422, 480])
async def test_4xx_is_not_retried(make_client, global_key, status):
    client = make_client(lambda r: json_response({"message": "nope"}, status=status))
    with pytest.raises(NeshanError) as exc:
        await client.get_json("/x", service="search", params={})
    assert exc.value.status == status
    assert len(client.requests) == 1


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(400, json={"msg": "bad coords"}), "bad coords"),
        (httpx.Response(400, json={"error": "e"}), "e"),
        (httpx.Response(400, json={"detail": "d"}), "d"),
        (httpx.Response(400, text="plain text body"), "plain text body"),
        (httpx.Response(400, text=""), "HTTP 400"),
    ],
)
async def test_error_message_extraction(make_client, global_key, response, message):
    client = make_client(lambda r: response)
    with pytest.raises(NeshanError) as exc:
        await client.get_json("/x", service="search", params={})
    assert exc.value.message == message


async def test_network_errors_are_retried_then_reported(make_client, global_key, sleeps):
    def boom(request):
        raise httpx.ConnectError("refused", request=request)

    client = make_client(boom)
    with pytest.raises(NeshanError) as exc:
        await client.get_json("/x", service="search", params={})
    assert exc.value.status is None
    assert "Network failure" in exc.value.message
    assert len(client.requests) == settings.max_retries + 1
