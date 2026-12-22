"""Handlers for the search domain: call the service, project the raw response."""

from __future__ import annotations

from typing import Any

from neshan_mcp.errors import handle_api_errors
from neshan_mcp.schemas.search import (
    GeocodeCandidate,
    GeocodeInput,
    GeocodeOutput,
    GeocodePlusInput,
    ReverseGeocodeOutput,
    ReverseInput,
    SearchInput,
    SearchItem,
    SearchLayer,
    SearchLayersOutput,
    SearchOutput,
)
from neshan_mcp.search_layers import SEARCH_LAYERS, SEARCH_LAYERS_CATALOG_VERSION
from neshan_mcp.services import search as search_service
from neshan_mcp.services.client import NeshanClient
from neshan_mcp.utils.deeplinks import point_links

# The upstream /v3/search has no limit parameter, so results are truncated here.
# This cap holds whatever limit the caller passed.
MAX_SEARCH_RESULTS = 25


def _text(value: Any) -> str | None:
    """Neshan sends "" for missing strings; treat blank as absent."""
    if value is None:
        return None
    text = str(value)
    return text if text.strip() else None


def _links(lat: float | None, lng: float | None):
    return point_links(lat, lng) if lat is not None and lng is not None else None


def _project_search_item(item: dict[str, Any]) -> SearchItem:
    location = item.get("location") or {}
    lat, lng = location.get("y"), location.get("x")  # plain degrees: x = lng, y = lat
    return SearchItem(
        title=_text(item.get("title")),
        address=_text(item.get("address")),
        category=_text(item.get("category")) or _text(item.get("type")),
        lat=lat,
        lng=lng,
        distance=item.get("distance"),
        poi_hash=_text(item.get("poiHash")),
        # A missing poiHash means Neshan has no verified record, not that the place is gone.
        verified_details_available="poiHash" in item,
        neshan_links=_links(lat, lng),
    )


def _geocode_items(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Plus returns {"items": [...]}; tolerate a single top-level result as well."""
    items = raw.get("items")
    if isinstance(items, list):
        return [item for item in items if isinstance(item, dict)]
    single = isinstance(raw.get("location"), dict) or _first(raw, "lat", "latitude") is not None
    return [raw] if single else []


def _first(data: dict[str, Any], *keys: str) -> Any:
    return next((data[key] for key in keys if data.get(key) is not None), None)


def _project_geocode_item(item: dict[str, Any]) -> GeocodeCandidate:
    # Plus nests {latitude, longitude}; plain geocoding may answer {x, y} or top-level lat/lng.
    location = item.get("location") if isinstance(item.get("location"), dict) else {}
    lat = _first(location, "latitude", "y")
    lng = _first(location, "longitude", "x")
    if lat is None or lng is None:
        lat, lng = _first(item, "lat", "latitude"), _first(item, "lng", "longitude")
    return GeocodeCandidate(
        lat=lat,
        lng=lng,
        province=_text(item.get("province")),
        city=_text(item.get("city")),
        neighbourhood=_text(item.get("neighbourhood")),
        unmatched_term=_text(item.get("unMatchedTerm")),
        neshan_links=_links(lat, lng),
    )


def _project_geocode(raw: dict[str, Any]) -> GeocodeOutput:
    items = [_project_geocode_item(item) for item in _geocode_items(raw)]
    return GeocodeOutput(items=items, is_ambiguous=len(items) > 1)


@handle_api_errors
async def handle_search(
    client: NeshanClient,
    term: str,
    lat: float,
    lng: float,
    *,
    sw_lat: float | None = None,
    sw_lng: float | None = None,
    ne_lat: float | None = None,
    ne_lng: float | None = None,
    layer_slug: str | None = None,
    limit: int = 10,
) -> SearchOutput:
    raw = await search_service.search(
        client,
        SearchInput(
            term=term,
            lat=lat,
            lng=lng,
            sw_lat=sw_lat,
            sw_lng=sw_lng,
            ne_lat=ne_lat,
            ne_lng=ne_lng,
            layer_slug=layer_slug,
        ),
    )
    raw_items = raw.get("items") if isinstance(raw.get("items"), list) else []
    capped = max(1, min(limit, MAX_SEARCH_RESULTS))
    items = [_project_search_item(i) for i in raw_items if isinstance(i, dict)][:capped]
    return SearchOutput(items=items, is_ambiguous=len(items) > 1)


@handle_api_errors
async def handle_reverse_geocode(
    client: NeshanClient, lat: float, lng: float
) -> ReverseGeocodeOutput:
    raw = await search_service.reverse_geocode(client, ReverseInput(lat=lat, lng=lng))
    return ReverseGeocodeOutput(
        formatted_address=_text(raw.get("formatted_address")),
        route_name=_text(raw.get("route_name")),
        route_type=_text(raw.get("route_type")),
        neighbourhood=_text(raw.get("neighbourhood")),
        city=_text(raw.get("city")),
        province=_text(raw.get("state")),
        county=_text(raw.get("county")),
        district=_text(raw.get("district")),
        village=_text(raw.get("village")),
        place=_text(raw.get("place")),
        municipality_zone=_text(raw.get("municipality_zone")),
        in_traffic_zone=raw.get("in_traffic_zone"),
        in_odd_even_zone=raw.get("in_odd_even_zone"),
        # Reverse geocoding never moves the point, so links use the input coordinates.
        neshan_links=point_links(lat, lng),
    )


@handle_api_errors
async def handle_geocode(client: NeshanClient, address: str) -> GeocodeOutput:
    raw = await search_service.geocode(client, GeocodeInput(address=address))
    return _project_geocode(raw)


@handle_api_errors
async def handle_geocode_plus(client: NeshanClient, **kwargs) -> GeocodeOutput:
    raw = await search_service.geocode_plus(client, GeocodePlusInput(**kwargs))
    return _project_geocode(raw)


def list_search_layers() -> SearchLayersOutput:
    return SearchLayersOutput(
        version=SEARCH_LAYERS_CATALOG_VERSION,
        layers=[SearchLayer(**layer) for layer in SEARCH_LAYERS],
    )
