# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview


This is **neshan-mcp** (v0.4.0): an MCP server wrapping the [Neshan Maps Platform](https://platform.neshan.org/docs) REST API. It exposes search, geocoding, place details, routing, isochrone, distance matrix, TSP, map matching, static maps, traffic analytics and VRP as MCP tools, plus local network-free GIS tools (distance, bearing, nearest point, points within polygon, bbox, area, buffer, polyline decoding) and two MCP resources (the search layer catalog and static map renders), usable by Claude Desktop, Cursor, and similar AI clients. Tool descriptions follow the platform-mcp reference project.

## Commands

```bash
# Install (editable, Python >= 3.11)
python3 -m venv .venv && .venv/bin/pip install -e .

# Run (stdio is the only transport)
neshan-mcp
```

Stack: FastMCP 4.x on the official `mcp` SDK 2.x. The server speaks MCP `2026-07-28` (stateless `server/discover`) and still accepts the `initialize` handshake (up to `2025-11-25`) for older clients.

```bash
# Tests (pytest + pytest-asyncio; no network needed)
.venv/bin/pip install -e ".[test]"
.venv/bin/pytest                    # everything
.venv/bin/pytest -m "not integration"   # skip the stdio subprocess tests
```

Tests live in `tests/`. `conftest.py` clears all `NESHAN_*` env vars per test and provides `make_client`, a `NeshanClient` backed by `httpx.MockTransport` that records requests, plus `sleeps` to capture retry back-off. `test_services.py` pins which endpoint and which service key every handler uses; extend its `CASES` when adding a service. Shared non-fixture helpers live in `tests/helpers.py` (don't import from `conftest.py`).

```bash
# Lint and format (config in pyproject; includes pep8-naming)
.venv/bin/ruff check && .venv/bin/ruff format --check
```

## Architecture

A four-layer pipeline: `tool → handler → service → NeshanClient`.

```
src/neshan_mcp/
  __init__.py      __version__ (from package metadata)
  __main__.py      `python -m neshan_mcp`
  server.py        create_server() (FastMCP + NeshanClient lifespan) and main(), the `neshan-mcp` entry point
  config.py        Settings dataclass (timeout, retries, log level) from env / .env
  constants.py     Endpoints (bump versions here), SERVICES, key env names
  auth.py          resolve_key(service), configured_services()
  errors.py        NeshanError, handle_api_errors (raises ToolError → isError=true), hint map
  tools/           thin MCP interface; only calls handlers, never services
  handlers/        Pydantic validation → service call → errors normalized by @handle_api_errors
  services/        build Neshan requests; no MCP knowledge
    client.py      NeshanClient — the only network I/O (httpx, retry, key injection)
  schemas/         Pydantic input and output models; common.py holds Latitude/Longitude/LatLng/
                   LatLngPair/Point, validate_pairs, ResponseDetail and OutputModel
  search_layers.py the layer_slug catalog (resource neshan://search/layers + a tool)
  utils/           coords, deeplinks, geometry (compact trimming), log, polyline, response
```

Each domain is one module with the same name in `tools/`, `handlers/`, `services/` and `schemas/`: `search`, `routing`, `static_map`, `map_view`, `traffic`, `vrp`, `point`, `gis` (plus `tools/deeplink.py`, which needs no API, and `schemas/geojson.py`, the static map overlay). `services/gis.py` is local math (haversine, turf's spherical area, shapely for buffer and point-in-polygon); it makes no requests and needs no key. Handlers import a service module as `<domain>_service` (e.g. `from neshan_mcp.services import routing as routing_service`). `tools/__init__.py:register_all` is the single registration point.

### API key resolution

Keys come only from the environment (or `.env`), read on every call:
1. `NESHAN_KEY_<SERVICE>` — per-service key, e.g. `NESHAN_KEY_STATIC`
2. `NESHAN_API_KEY` — global key for every service without its own

An empty value counts as unset. Service names are the keys of `constants.SERVICES`: `search`, `geocoding`, `routing`, `historical`, `matrix`, `tsp`, `map_matching`, `isochrone`, `static`, `static_arc`, `traffic`, `vrp`, `point`. A new service must be added there, and passed as `service=` from its service function.

Static map endpoints send the key as a query param (`key=`) instead of a header — handled in `NeshanClient.get_bytes_with_query_key`. The `httpx` logger is raised to WARNING so these URLs never reach the log.

Tools that return an image alongside data return a list `[dict, Image]`, or a `ToolResult` (as `neshan_static_map` does: image + resource_link + structured content); an `Image` nested inside a dict is serialized as a plain string by FastMCP.

### Response shaping

Handlers project raw Neshan responses into output models (subclasses of `schemas.common.OutputModel`, which drops `None` fields when serialized). Returning a model gives the tool an `outputSchema` and `structuredContent`. Don't annotate the return type of `OutputModel`'s wrap serializer: pydantic would use it as the output schema. Conventions, taken from the platform-mcp reference:
- `response_detail` (`compact` default / `full`) on direction, map matching and isochrone; compact drops polylines, and isochrone's compact mode replaces every `coordinates` array with `{omitted, point_count}` (`utils/geometry.py`).
- `is_ambiguous` is true whenever more than one candidate (search item, geocode item, route) comes back.
- Blank strings from Neshan are treated as absent.
- Output fields are snake_case, unlike the reference's camelCase.

## Conventions

- Standard Python naming (PEP 8): snake_case modules, functions and variables; PascalCase classes; absolute imports (`from neshan_mcp.x import y`). Enforced by ruff's `N` and `A` rules.
- Neshan's camelCase JSON fields stay camelCase only on the wire: models subclass `_ApiModel` in `schemas/vrp.py` (snake_case attributes, `alias_generator=to_camel`), and services dump with `by_alias=True`.
- Public tool names and argument names are the MCP contract. Don't rename them as part of a refactor (e.g. `neshan_get_point_by_hash(hash=...)` keeps `hash` with a `noqa: A002`).

## Adding a service within an existing domain

Add a function to `services/<domain>.py`, a model to `schemas/<domain>.py`, a `handle_*` function to `handlers/<domain>.py` (export it in `handlers/__init__.py`), and a tool in `tools/<domain>.py`. If it needs its own key, add it to `constants.SERVICES` and to `CASES` in `tests/test_services.py`.

## Adding a new domain

Create `<domain>.py` in each of `tools/`, `handlers/`, `services/` and `schemas/`, and add the tools module to `_MODULES` in `tools/__init__.py`. Add the tool names to `EXPECTED_TOOLS` in `tests/test_server.py` (and to `UNSTRUCTURED` there if the tool has no output model) and update the tool count in `tests/test_stdio.py`.

## Known caveats

- `neshan_reverse_geocode` uses `/v5/reverse`; some accounts require `/v4/reverse` — change `Endpoints.REVERSE` in `constants.py`.
- `neshan_isochrone` uses `/v2/isochrone` (params `latitude`, `longitude`, `polygons`, `dataset`; exactly one of `time`/`distance`), following the platform-mcp reference. Not yet checked against the public API with a real key; `/v1` took `location=lat,lng` and `polygon`.
- `neshan_static_map`'s `geojson` overlay is sent as a `geojson` query param on `/v5/static` (the gateway rewrites it to the renderer the reference calls). Not yet checked with a real key.
- `neshan_get_point_by_hash` reads `location.x/y` as plain WGS84 degrees (x = lng, y = lat), as the reference documents, not Web Mercator.
- The search layer catalog (`search_layers.py`) holds only confirmed slugs; extend it and bump its version when more are known.
- `neshan_map_matching` uses `/v3/map-matching` (POST, `{"path": "lat,lng|lat,lng"}`); override via `NESHAN_MAP_MATCHING_PATH` env var.
- `neshan_map_view` generates an HTML file using the Neshan Web SDK CDN (`static.neshan.org`). A **Web SDK key** (`map_key` arg) is required for base map tiles to load; without it markers and routes render on a blank background. Web SDK keys are separate from service keys and are obtained from [platform.neshan.org](https://platform.neshan.org). Output directory defaults to `$TMPDIR`; override with `NESHAN_MAP_OUTPUT_DIR` env var.
