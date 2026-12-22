"""Input and output schemas for the routing domain (direction, matrix, TSP, map matching,
isochrone)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from neshan_mcp.schemas.common import (
    Latitude,
    Longitude,
    NeshanLinks,
    OutputModel,
    validate_pairs,
)

Vehicle = Literal["car", "motorcycle", "pedestrian"]

_HISTORICAL_DATE_FORMAT = "%Y-%m-%dT%H:%M"

# Safety caps on request size. The upstream documents no limits of its own; these
# bound request and response size (a matrix response grows as origins x destinations).
MAX_WAYPOINTS = 25
MAX_MATRIX_POINTS = 25
MAX_TSP_WAYPOINTS = 25
MAX_PATH_POINTS = 200

IsochroneDataset = Literal[
    "PRIMARY",
    "MOTORCYCLE",
    "TYPICAL",
    "TYPICAL_WITHOUT_CLOSE_ROAD",
    "NO_TRAFFIC",
    "BICYCLE",
    "PEDESTRIAN",
    "HISTORICAL",
]


def _capped(points: list[list[float]], field: str, minimum: int, maximum: int) -> list[list[float]]:
    points = validate_pairs(points, field=field, minimum=minimum)
    if len(points) > maximum:
        raise ValueError(f"'{field}' accepts at most {maximum} points, got {len(points)}.")
    return points


class DirectionInput(BaseModel):
    origin_lat: Latitude
    origin_lng: Longitude
    dest_lat: Latitude
    dest_lng: Longitude
    vehicle: Vehicle = "car"
    waypoints: list[list[float]] | None = None
    avoid_traffic_zone: bool = False
    avoid_odd_even_zone: bool = False
    alternative: bool = False
    bearing: int | None = Field(default=None, ge=0, le=360)

    @field_validator("waypoints")
    @classmethod
    def _check_waypoints(cls, v):
        if v:
            return _capped(v, "waypoints", 1, MAX_WAYPOINTS)
        return v


class MatrixInput(BaseModel):
    origins: list[list[float]]
    destinations: list[list[float]]

    @field_validator("origins")
    @classmethod
    def _v_origins(cls, v):
        return _capped(v, "origins", 1, MAX_MATRIX_POINTS)

    @field_validator("destinations")
    @classmethod
    def _v_destinations(cls, v):
        return _capped(v, "destinations", 1, MAX_MATRIX_POINTS)


class TspInput(BaseModel):
    waypoints: list[list[float]]
    round_trip: bool = True
    source_is_any_point: bool = False
    last_is_any_point: bool = False

    @field_validator("waypoints")
    @classmethod
    def _v_waypoints(cls, v):
        return _capped(v, "waypoints", 2, MAX_TSP_WAYPOINTS)


class MapMatchingInput(BaseModel):
    path_points: list[list[float]]

    @field_validator("path_points")
    @classmethod
    def _v_points(cls, v):
        return _capped(v, "path_points", 2, MAX_PATH_POINTS)


class HistoricalDirectionInput(BaseModel):
    origin_lat: Latitude
    origin_lng: Longitude
    dest_lat: Latitude
    dest_lng: Longitude
    routing_type: Literal["DepartAt", "ArriveAt"]
    date_time: str
    avoid_traffic_zone: bool = False
    alternative: bool = False

    @field_validator("date_time")
    @classmethod
    def _check_date_time(cls, v):
        try:
            datetime.strptime(v, _HISTORICAL_DATE_FORMAT)
        except ValueError:
            raise ValueError(f"date_time must match 'YYYY-MM-DDThh:mm', got: {v!r}") from None
        return v


class IsochroneInput(BaseModel):
    lat: Latitude
    lng: Longitude
    distance: float | None = Field(default=None, gt=0)
    time: float | None = Field(default=None, gt=0)
    polygon: bool = False
    denoise: float = Field(default=0.0, ge=0.0, le=1.0)
    dataset: IsochroneDataset | None = None

    @model_validator(mode="after")
    def _exactly_one_limit(self) -> IsochroneInput:
        # The upstream accepts a time or a distance limit, never both in one request.
        if self.distance is not None and self.time is not None:
            raise ValueError(
                "Provide only one of 'time' or 'distance' per isochrone request, not both."
            )
        if self.distance is None and self.time is None:
            raise ValueError("Provide exactly one of 'time' (minutes) or 'distance' (kilometers).")
        return self


# --- Outputs ---------------------------------------------------------------


class Route(OutputModel):
    distance_value: int | float | None = Field(
        default=None, description="Route distance in meters."
    )
    distance_text: str | None = Field(
        default=None, description="Human-readable distance; only for a route with a single leg."
    )
    duration_value: int | float | None = Field(
        default=None, description="Route duration in seconds."
    )
    duration_text: str | None = Field(
        default=None, description="Human-readable duration; only for a route with a single leg."
    )
    overview_polyline: str | None = Field(
        default=None,
        description='Encoded polyline, only present when response_detail is "full". Pass it '
        "as encoded_polyline to neshan_map_view to draw the route.",
    )


class DirectionOutput(Route):
    alternative_routes: list[Route] | None = Field(
        default=None,
        description="Routes beyond the primary one, present only when alternative was true and "
        "more than one route came back.",
    )
    is_ambiguous: bool = Field(
        description="True whenever more than one route was returned. Never silently treat the "
        'primary route as "the" answer when this is true.'
    )
    neshan_links: NeshanLinks = Field(description="Deeplinks opening this route in Neshan.")


class DistanceMatrixOutput(OutputModel):
    distances: list[list[int | float | None]] = Field(
        description="distances[i][j] is the driving distance in meters from origins[i] to "
        "destinations[j]; null when there is no route."
    )
    durations: list[list[int | float | None]] = Field(
        description="durations[i][j] is the driving duration in seconds from origins[i] to "
        "destinations[j]."
    )
    statuses: list[list[str | None]] = Field(
        description='statuses[i][j] is the per-pair status from Neshan (e.g. "OK", "ZERO_RESULTS").'
    )


class TspStop(OutputModel):
    index: int = Field(description="Position of this stop in the input waypoints array.")
    lat: float = Field(description="Latitude of the stop, snapped to the road network.")
    lng: float = Field(description="Longitude of the stop, snapped to the road network.")
    name: str | None = Field(default=None, description="Street the stop was snapped to.")


class TspOutput(OutputModel):
    order: list[int] = Field(
        description="Optimized visiting order, as indices into the input waypoints array."
    )
    stops: list[TspStop] = Field(description="The stops in optimized visiting order.")


class SnappedPoint(OutputModel):
    lat: float = Field(description="Latitude of the point, snapped onto the road.")
    lng: float = Field(description="Longitude of the point, snapped onto the road.")
    original_index: int = Field(description="Position of this point in the input path_points.")


class MapMatchingOutput(OutputModel):
    snapped_points: list[SnappedPoint] = Field(
        description="Each input point snapped onto the road network."
    )
    matched_polyline: str | None = Field(
        default=None,
        description="Encoded polyline of the snapped route, only present when response_detail is "
        '"full".',
    )


IsochroneOutput = dict[str, Any]
