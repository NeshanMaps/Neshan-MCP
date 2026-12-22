# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview


This is **neshan-mcp** (v0.4.0): an MCP server wrapping the [Neshan Maps Platform](https://platform.neshan.org/docs) REST API. It exposes search, geocoding, routing, isochrone, distance matrix, TSP, static maps, traffic analytics, point-by-hash lookup, and VRP as MCP tools usable by Claude Desktop, Cursor, and similar AI clients.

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
  schemas/         Pydantic input models; common.py holds Latitude/Longitude/LatLng/validate_pairs
  utils/           coords, deeplinks, log, response (trim_response drops null fields)
```

Each domain is one module with the same name in `tools/`, `handlers/`, `services/` and `schemas/`: `search`, `routing`, `static_map`, `map_view`, `traffic`, `vrp`, `point` (plus `tools/deeplink.py`, which needs no API). Handlers import a service module as `<domain>_service` (e.g. `from neshan_mcp.services import routing as routing_service`). `tools/__init__.py:register_all` is the single registration point.

### API key resolution

Keys come only from the environment (or `.env`), read on every call:
1. `NESHAN_KEY_<SERVICE>` — per-service key, e.g. `NESHAN_KEY_STATIC`
2. `NESHAN_API_KEY` — global key for every service without its own

An empty value counts as unset. Service names are the keys of `constants.SERVICES`: `search`, `geocoding`, `routing`, `historical`, `matrix`, `tsp`, `map_matching`, `isochrone`, `static`, `static_arc`, `traffic`, `vrp`, `point`. A new service must be added there, and passed as `service=` from its service function.

Static map endpoints send the key as a query param (`key=`) instead of a header — handled in `NeshanClient.get_bytes_with_query_key`. The `httpx` logger is raised to WARNING so these URLs never reach the log.

Tools that return an image alongside data return a list `[dict, Image]`; an `Image` nested inside a dict is serialized as a plain string by FastMCP.

## Conventions

- Standard Python naming (PEP 8): snake_case modules, functions and variables; PascalCase classes; absolute imports (`from neshan_mcp.x import y`). Enforced by ruff's `N` and `A` rules.
- Neshan's camelCase JSON fields stay camelCase only on the wire: models subclass `_ApiModel` in `schemas/vrp.py` (snake_case attributes, `alias_generator=to_camel`), and services dump with `by_alias=True`.
- Public tool names and argument names are the MCP contract. Don't rename them as part of a refactor (e.g. `neshan_get_point_by_hash(hash=...)` keeps `hash` with a `noqa: A002`).

## Adding a service within an existing domain

Add a function to `services/<domain>.py`, a model to `schemas/<domain>.py`, a `handle_*` function to `handlers/<domain>.py` (export it in `handlers/__init__.py`), and a tool in `tools/<domain>.py`. If it needs its own key, add it to `constants.SERVICES` and to `CASES` in `tests/test_services.py`.

## Adding a new domain

Create `<domain>.py` in each of `tools/`, `handlers/`, `services/` and `schemas/`, and add the tools module to `_MODULES` in `tools/__init__.py`.

## Known caveats

- `neshan_reverse_geocode` uses `/v5/reverse`; some accounts require `/v4/reverse` — change `Endpoints.REVERSE` in `constants.py`.
- `neshan_map_matching` uses `/v3/map-matching` (POST, `{"path": "lat,lng|lat,lng"}`); override via `NESHAN_MAP_MATCHING_PATH` env var.
- `neshan_map_view` generates an HTML file using the Neshan Web SDK CDN (`static.neshan.org`). A **Web SDK key** (`map_key` arg) is required for base map tiles to load; without it markers and routes render on a blank background. Web SDK keys are separate from service keys and are obtained from [platform.neshan.org](https://platform.neshan.org). Output directory defaults to `$TMPDIR`; override with `NESHAN_MAP_OUTPUT_DIR` env var.
