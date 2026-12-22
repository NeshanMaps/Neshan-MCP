"""MCP tool definitions for the routing domain."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastmcp import FastMCP
from pydantic import Field

from neshan_mcp import handlers
from neshan_mcp.schemas.common import (
    RESPONSE_DETAIL_DESCRIPTION,
    Latitude,
    LatLngPair,
    Longitude,
    ResponseDetail,
)
from neshan_mcp.schemas.routing import (
    MAX_MATRIX_POINTS,
    MAX_PATH_POINTS,
    MAX_TSP_WAYPOINTS,
    MAX_WAYPOINTS,
    DirectionOutput,
    DistanceMatrixOutput,
    IsochroneDataset,
    MapMatchingOutput,
    TspOutput,
    Vehicle,
)
from neshan_mcp.services.client import NeshanClient

TrafficMode = Literal["live", "no_traffic", "typical", "historical"]
Detail = Annotated[ResponseDetail, Field(description=RESPONSE_DETAIL_DESCRIPTION)]


def _points(minimum: int, maximum: int, description: str) -> Any:
    return Annotated[
        list[LatLngPair], Field(min_length=minimum, max_length=maximum, description=description)
    ]


def register(mcp: FastMCP, client: NeshanClient) -> None:
    @mcp.tool(title="Direction")
    async def neshan_direction(
        origin_lat: Annotated[Latitude, Field(description="Latitude of the route origin.")],
        origin_lng: Annotated[Longitude, Field(description="Longitude of the route origin.")],
        dest_lat: Annotated[Latitude, Field(description="Latitude of the route destination.")],
        dest_lng: Annotated[Longitude, Field(description="Longitude of the route destination.")],
        traffic_mode: Annotated[
            TrafficMode,
            Field(
                description='"live" (default): current traffic, for "how long if I leave now". '
                '"no_traffic": static road speeds, traffic ignored. "typical": pattern-based '
                "traffic refreshed every 15 minutes, a stable ETA when live traffic is flaky. "
                '"historical": ETA for a future date/time from historical patterns; requires '
                "routing_type and date_time; Tehran, Mashhad and Karaj only, up to one week "
                "ahead."
            ),
        ] = "live",
        vehicle: Annotated[
            Vehicle,
            Field(
                description='Routing profile. "motorcycle" gets motorcycle-specific routing '
                '(relevant to the traffic-zone and odd/even restrictions). Must stay "car" '
                'when traffic_mode is "historical".'
            ),
        ] = "car",
        waypoints: Annotated[
            list[LatLngPair] | None,
            Field(
                min_length=1,
                max_length=MAX_WAYPOINTS,
                description=f"Intermediate [lat, lng] stops between origin and destination, in "
                f"visit order. Capped at {MAX_WAYPOINTS}. Not usable with traffic_mode "
                f'"historical".',
            ),
        ] = None,
        avoid_traffic_zone: Annotated[
            bool, Field(description="Avoid the central traffic zone (طرح ترافیک).")
        ] = False,
        avoid_odd_even_zone: Annotated[
            bool,
            Field(
                description="Avoid the odd/even plate zone (زوج و فرد). Not usable with "
                'traffic_mode "historical".'
            ),
        ] = False,
        alternative: Annotated[
            bool,
            Field(
                description="Also request alternative routes. When more than one route comes "
                "back the result is marked is_ambiguous: never assume the first route is the "
                "answer; present or choose among them deliberately."
            ),
        ] = False,
        bearing: Annotated[
            int | None,
            Field(
                ge=0,
                le=360,
                description="Initial compass heading (degrees) at the origin. Only with "
                'traffic_mode "live" or "typical".',
            ),
        ] = None,
        routing_type: Annotated[
            Literal["DepartAt", "ArriveAt"] | None,
            Field(
                description='Required with traffic_mode "historical": whether date_time is the '
                "departure or the arrival time."
            ),
        ] = None,
        date_time: Annotated[
            str | None,
            Field(
                description='Required with traffic_mode "historical": "YYYY-MM-DDThh:mm" '
                "(no timezone, UTC+0)."
            ),
        ] = None,
        response_detail: Detail = "compact",
    ) -> DirectionOutput:
        """Compute a car, motorcycle or pedestrian route between two coordinates, with
        optional waypoints, traffic modes and Iran-specific restrictions (traffic-zone
        and odd/even-plate avoidance). Returns distance, duration, alternatives and
        Neshan deeplinks.

        Use this for road distance/duration, not straight-line distance (use the local
        neshan_distance tool for that). Each call is a network request: pick one
        traffic_mode per call rather than calling repeatedly to compare modes, unless
        the user actually needs the comparison. response_detail defaults to "compact"
        (no polyline); pass "full" only when you will draw the route, e.g. with
        neshan_map_view.
        """
        return await handlers.handle_direction(
            client,
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            dest_lat=dest_lat,
            dest_lng=dest_lng,
            traffic_mode=traffic_mode,
            vehicle=vehicle,
            waypoints=[list(p) for p in waypoints] if waypoints else None,
            avoid_traffic_zone=avoid_traffic_zone,
            avoid_odd_even_zone=avoid_odd_even_zone,
            alternative=alternative,
            bearing=bearing,
            routing_type=routing_type,
            date_time=date_time,
            response_detail=response_detail,
        )

    @mcp.tool(title="Distance matrix")
    async def neshan_distance_matrix(
        origins: _points(
            1, MAX_MATRIX_POINTS, f"Origin [lat, lng] points. Capped at {MAX_MATRIX_POINTS}."
        ),
        destinations: _points(
            1, MAX_MATRIX_POINTS, f"Destination [lat, lng] points. Capped at {MAX_MATRIX_POINTS}."
        ),
    ) -> DistanceMatrixOutput:
        """Compute driving distance and duration from every origin to every destination
        in one call (an origins x destinations matrix).

        Use this instead of calling neshan_direction repeatedly to compare many pairs:
        one matrix call is far cheaper than N*M direction calls. For a single pair,
        prefer neshan_direction, which also returns route geometry.
        """
        return await handlers.handle_distance_matrix(
            client, [list(p) for p in origins], [list(p) for p in destinations]
        )

    @mcp.tool(title="TSP (traveling salesman)")
    async def neshan_tsp(
        waypoints: _points(
            2,
            MAX_TSP_WAYPOINTS,
            f"[lat, lng] points to visit, in any order; the tool finds the shortest visiting "
            f"order. Capped at {MAX_TSP_WAYPOINTS}.",
        ),
        round_trip: Annotated[
            bool, Field(description="Whether the route must return to its starting point.")
        ] = True,
        source_is_any_point: Annotated[
            bool,
            Field(
                description="Let the optimizer pick any waypoint as the start, not waypoints[0]."
            ),
        ] = False,
        last_is_any_point: Annotated[
            bool,
            Field(description="Let the optimizer pick any waypoint as the end, not the last one."),
        ] = False,
    ) -> TspOutput:
        """Find the shortest order to visit a set of waypoints (a traveling-salesman
        route), optionally round-trip.

        Use this when you need an optimal visiting ORDER for 3+ stops, not the distance
        between two fixed points (neshan_direction) or a full vehicle-routing problem
        with capacities and time windows (neshan_vrp_logistic). Returns only the order
        and the road-snapped stops, with no total distance, duration or geometry: call
        neshan_direction with the ordered stops as waypoints if you need those.
        """
        return await handlers.handle_tsp(
            client,
            waypoints=[list(p) for p in waypoints],
            round_trip=round_trip,
            source_is_any_point=source_is_any_point,
            last_is_any_point=last_is_any_point,
        )

    @mcp.tool(title="Map matching")
    async def neshan_map_matching(
        path_points: _points(
            2,
            MAX_PATH_POINTS,
            f"Raw [lat, lng] GPS trace points, in order, to snap onto the road network. "
            f"Capped at {MAX_PATH_POINTS}.",
        ),
        response_detail: Detail = "compact",
    ) -> MapMatchingOutput:
        """Snap a noisy sequence of GPS points onto the road network, returning each
        point snapped onto the road and (with response_detail "full") the matched route
        polyline.

        Use this only for a real recorded GPS trace, not as a substitute for
        neshan_direction (which already follows roads) or neshan_decode_polyline (a
        local tool for an already-encoded polyline). A trace that can't be matched to
        any road is reported as an error.
        """
        return await handlers.handle_map_matching(
            client, [list(p) for p in path_points], response_detail=response_detail
        )

    @mcp.tool(title="Isochrone")
    async def neshan_isochrone(
        lat: Annotated[Latitude, Field(description="Latitude of the isochrone center.")],
        lng: Annotated[Longitude, Field(description="Longitude of the isochrone center.")],
        time: Annotated[
            float | None,
            Field(
                gt=0,
                description="Travel time limit in minutes. Give exactly one of time or distance.",
            ),
        ] = None,
        distance: Annotated[
            float | None,
            Field(
                gt=0,
                description="Travel distance limit in kilometers. Give exactly one of time or "
                "distance.",
            ),
        ] = None,
        dataset: Annotated[
            IsochroneDataset | None,
            Field(
                description="Routing dataset / travel mode used to compute reachability. Omit "
                "to use the upstream default."
            ),
        ] = None,
        polygon: Annotated[
            bool,
            Field(description="Return the reachable area as polygons instead of lines."),
        ] = False,
        denoise: Annotated[
            float,
            Field(
                ge=0,
                le=1,
                description="Boundary smoothing: 0 = full detail, 1 = maximum smoothing.",
            ),
        ] = 0.0,
        response_detail: Detail = "compact",
    ) -> dict[str, Any]:
        """Compute the area reachable from a point within a travel time or a travel
        distance (an isochrone), as Neshan's GeoJSON response.

        Pass exactly one of time (minutes) or distance (kilometers); both, or neither,
        is an error. Use this for "what can I reach within N minutes / N km of X", not
        point-to-point routing (neshan_direction) or nearby-place search
        (neshan_search). response_detail defaults to "compact", which replaces every
        coordinates array with {omitted, point_count}; pass "full" only when you will
        render the shape.
        """
        return await handlers.handle_isochrone(
            client,
            response_detail=response_detail,
            lat=lat,
            lng=lng,
            distance=distance,
            time=time,
            polygon=polygon,
            denoise=denoise,
            dataset=dataset,
        )
