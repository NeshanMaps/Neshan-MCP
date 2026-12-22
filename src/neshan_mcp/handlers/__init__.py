"""Request handlers grouped by domain."""

from .mapHandler import handle_static_map, handle_static_map_arc
from .mapViewHandler import handle_map_view
from .pointHandler import handle_get_point
from .routingHandler import (
    handle_direction,
    handle_distance_matrix,
    handle_isochrone,
    handle_map_matching,
    handle_tsp,
)
from .searchHandler import (
    handle_geocode,
    handle_geocode_plus,
    handle_reverse_geocode,
    handle_search,
)
from .trafficHandler import handle_traffic_analytics
from .vrpHandler import handle_vrp_logistic

__all__ = [
    "handle_direction",
    "handle_distance_matrix",
    "handle_geocode",
    "handle_geocode_plus",
    "handle_get_point",
    "handle_isochrone",
    "handle_map_matching",
    "handle_map_view",
    "handle_reverse_geocode",
    "handle_search",
    "handle_static_map",
    "handle_static_map_arc",
    "handle_traffic_analytics",
    "handle_tsp",
    "handle_vrp_logistic",
]
