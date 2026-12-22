"""Constant values: base URL, endpoint paths/versions, services and key env names."""

from __future__ import annotations

import os

BASE_URL = os.getenv("NESHAN_BASE_URL", "https://api.neshan.org")


class Endpoints:
    """Relative paths under BASE_URL. Versions kept explicit for easy bumps."""

    SEARCH = "/v3/search"
    REVERSE = "/v5/reverse"
    GEOCODING = "/geocoding/v1"
    GEOCODING_PLUS = "/geocoding/v1/plus"
    DIRECTION = "/v4/direction"
    DIRECTION_NO_TRAFFIC = "/v4/direction/no-traffic"
    DIRECTION_TYPICAL = "/v1/direction/typical"
    DIRECTION_HISTORICAL = "/v1/direction/historical"
    DISTANCE_MATRIX = "/v1/distance-matrix"
    TSP = "/v3/trip"
    STATIC_MAP = "/v5/static"
    STATIC_MAP_ARC = "/v4/static/arc"
    ISOCHRONE = "/v2/isochrone"
    TRAFFIC_ANALYTICS = "/navigation/traffic/analytics/v0.1"
    VRP_LOGISTIC = "/vrp/logistic"
    POINT = "/v1/point"
    MAP_MATCHING = os.getenv("NESHAN_MAP_MATCHING_PATH", "/v3/map-matching")


# Services that need their own API key, with the tools that use each one.
# Each service reads NESHAN_KEY_<SERVICE> first, then falls back to NESHAN_API_KEY.
SERVICES: dict[str, str] = {
    "search": "Place search and reverse geocoding (neshan_search, neshan_reverse_geocode)",
    "geocoding": "Address to coordinates (neshan_geocode, neshan_geocode_plus)",
    "routing": "Routing: live, no-traffic and typical modes (neshan_direction)",
    "historical": "Routing: historical mode (neshan_direction, traffic_mode='historical')",
    "matrix": "Distance matrix (neshan_distance_matrix)",
    "tsp": "Multi-stop route optimization (neshan_tsp)",
    "map_matching": "Snap GPS points to roads (neshan_map_matching)",
    "isochrone": "Reachable area, /v2 with dataset (neshan_isochrone)",
    "static": "Static map image (neshan_static_map)",
    "static_arc": "Static map image with an arc (neshan_static_map_arc)",
    "traffic": "Traffic analytics (neshan_traffic_analytics)",
    "vrp": "Fleet routing (neshan_vrp_logistic)",
    "point": "Place details by hash (neshan_get_point_by_hash)",
}

DEFAULT_KEY_ENV = "NESHAN_API_KEY"


def service_key_env(service: str) -> str:
    """Name of the env variable that holds a per-service key override."""
    return f"NESHAN_KEY_{service.upper()}"
