"""Handlers: validate input, call a service, normalize errors. One module per domain."""

from neshan_mcp.handlers.gis import (
    handle_area,
    handle_bbox,
    handle_bearing,
    handle_buffer,
    handle_decode_polyline,
    handle_distance,
    handle_nearest_point,
    handle_points_within_polygon,
)
from neshan_mcp.handlers.map_view import handle_map_view
from neshan_mcp.handlers.point import handle_get_point
from neshan_mcp.handlers.routing import (
    handle_direction,
    handle_distance_matrix,
    handle_isochrone,
    handle_map_matching,
    handle_tsp,
)
from neshan_mcp.handlers.search import (
    handle_geocode,
    handle_geocode_plus,
    handle_reverse_geocode,
    handle_search,
    list_search_layers,
)
from neshan_mcp.handlers.static_map import handle_static_map, handle_static_map_arc
from neshan_mcp.handlers.traffic import handle_traffic_analytics
from neshan_mcp.handlers.vrp import handle_vrp_logistic

__all__ = [
    "handle_area",
    "handle_bbox",
    "handle_bearing",
    "handle_buffer",
    "handle_decode_polyline",
    "handle_direction",
    "handle_distance",
    "handle_distance_matrix",
    "handle_geocode",
    "handle_geocode_plus",
    "handle_get_point",
    "handle_isochrone",
    "handle_map_matching",
    "handle_map_view",
    "handle_nearest_point",
    "handle_points_within_polygon",
    "handle_reverse_geocode",
    "handle_search",
    "handle_static_map",
    "handle_static_map_arc",
    "handle_traffic_analytics",
    "handle_tsp",
    "handle_vrp_logistic",
    "list_search_layers",
]
