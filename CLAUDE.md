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

Tests live in `tests/`. `conftest.py` clears all `NESHAN_*` env vars per test and provides `make_client`, a `NeshanClient` backed by `httpx.MockTransport` that records requests, plus `sleeps` to capture retry back-off. `test_services.py` pins which endpoint and which service key every handler uses; extend its `CASES` when adding a service. Linting/type checking are not configured.

## Architecture

The codebase follows a strict four-layer pipeline: `tool → handler → service → NeshanClient`

```
tools/         thin MCP interface; only calls handler, never service directly
handlers/      Pydantic validation → service call → normalize errors via @handle_api_errors
services/      map args to Neshan API endpoints; no MCP knowledge
services/base/ NeshanClient — sole outbound network point to the Neshan REST API (httpx, retry, key injection)
```


All domains (`search`, `routing`, `map`, `traffic`, `vrp`, `point`) are organized in parallel across all four layers. `tools/__init__.py:register_all` is the single registration point.


### Key files

- `createServer.py` — FastMCP factory; wires `NeshanClient` lifespan + `register_all`
- `constants.py` — endpoint paths (bump versions here) and `SERVICES`, the list of key-scoped services
- `appConfig.py` — `Settings` dataclass (timeout, retries, log level) read from env / `.env`
- `auth/apiKeyResolver.py` — `resolve_key(service)`: `NESHAN_KEY_<SERVICE>` → `NESHAN_API_KEY`
- `utils/apiErrorHandler.py` — `NeshanError`, `handle_api_errors` decorator (raises `ToolError`, so clients get `isError=true`), error hint map
- `utils/responseTrimmer.py` — shared response post-processing (drops null fields)

### API key resolution

Keys come only from the environment (or `.env`), read on every call:
1. `NESHAN_KEY_<SERVICE>` — per-service key, e.g. `NESHAN_KEY_STATIC`
2. `NESHAN_API_KEY` — global key for every service without its own

An empty value counts as unset. Service names are the keys of `constants.SERVICES`: `search`, `geocoding`, `routing`, `historical`, `matrix`, `tsp`, `map_matching`, `isochrone`, `static`, `static_arc`, `traffic`, `vrp`, `point`. A new service must be added there, and passed as `service=` from its service function.

Static map endpoints send the key as a query param (`key=`) instead of a header — handled in `NeshanClient.get_bytes_with_query_key`. The `httpx` logger is raised to WARNING so these URLs never reach the log.

Tools that return an image alongside data return a list `[dict, Image]`; an `Image` nested inside a dict is serialized as a plain string by FastMCP.

## Naming convention

File names are **camelCase** (e.g., `searchHandler.py`, `neshanClient.py`) — intentional deviation from Python's `snake_case` convention to stay consistent with the reference layout.

## Adding a new service within an existing domain

Add the method to `<domain>Service`, `<domain>Schema`, `<domain>Handler`, and `<domain>Tools`.

## Adding a new domain

Create a subdirectory in each of `tools/`, `handlers/`, `schemas/`, and `services/`. Register the new tools file in `tools/__init__.py:register_all`.

## Known caveats

- `neshan_reverse_geocode` uses `/v5/reverse`; some accounts require `/v4/reverse` — change `Endpoints.REVERSE` in `constants.py`.
- `neshan_map_matching` uses `/v3/map-matching` (POST, `{"path": "lat,lng|lat,lng"}`); override via `NESHAN_MAP_MATCHING_PATH` env var.
- `neshan_map_view` generates an HTML file using the Neshan Web SDK CDN (`static.neshan.org`). A **Web SDK key** (`map_key` arg) is required for base map tiles to load; without it markers and routes render on a blank background. Web SDK keys are separate from service keys and are obtained from [platform.neshan.org](https://platform.neshan.org). Output directory defaults to `$TMPDIR`; override with `NESHAN_MAP_OUTPUT_DIR` env var.
