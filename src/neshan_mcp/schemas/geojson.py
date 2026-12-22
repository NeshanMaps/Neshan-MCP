"""GeoJSON overlay accepted by neshan_static_map, in {lat, lng} coordinate order.

Coordinates use this project's {lat, lng} objects rather than GeoJSON's native
[lng, lat] arrays, so output from other tools (neshan_buffer rings,
neshan_decode_polyline points, search coordinates) can be passed straight in.
to_geojson() converts to real [lng, lat] GeoJSON for the upstream request.
GeometryCollection is deliberately not accepted.
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from neshan_mcp.schemas.common import Point

MAX_GEOJSON_FEATURES = 50
MAX_GEOJSON_COORDINATES = 300
MAX_GEOJSON_STRING_LENGTH = 8000

Line = Annotated[list[Point], Field(min_length=2)]
Ring = Annotated[list[Point], Field(min_length=4)]


class StyleProperties(BaseModel):
    """Per-feature styling; the renderer uses only what fits the geometry type."""

    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True, extra="forbid")

    marker: str | None = Field(
        default=None, min_length=1, description="Marker color/style for a Point/MultiPoint."
    )
    stroke_color: str | None = Field(
        default=None, alias="stroke-color", min_length=1, description="Line color."
    )
    stroke_width: float | None = Field(
        default=None, alias="stroke-width", gt=0, description="Line width."
    )
    stroke_opacity: float | None = Field(
        default=None, alias="stroke-opacity", ge=0, le=1, description="Line opacity, 0-1."
    )
    fill_color: str | None = Field(
        default=None, alias="fill-color", min_length=1, description="Polygon fill color."
    )
    fill_opacity: float | None = Field(
        default=None, alias="fill-opacity", ge=0, le=1, description="Polygon fill opacity, 0-1."
    )


class PointGeometry(BaseModel):
    type: Literal["Point"]
    coordinates: Point


class LineStringGeometry(BaseModel):
    type: Literal["LineString"]
    coordinates: Line


class PolygonGeometry(BaseModel):
    type: Literal["Polygon"]
    coordinates: Annotated[list[Ring], Field(min_length=1)]


class MultiPointGeometry(BaseModel):
    type: Literal["MultiPoint"]
    coordinates: Annotated[list[Point], Field(min_length=1)]


class MultiLineStringGeometry(BaseModel):
    type: Literal["MultiLineString"]
    coordinates: Annotated[list[Line], Field(min_length=1)]


class MultiPolygonGeometry(BaseModel):
    type: Literal["MultiPolygon"]
    coordinates: Annotated[list[Annotated[list[Ring], Field(min_length=1)]], Field(min_length=1)]


Geometry = Annotated[
    PointGeometry
    | LineStringGeometry
    | PolygonGeometry
    | MultiPointGeometry
    | MultiLineStringGeometry
    | MultiPolygonGeometry,
    Field(discriminator="type"),
]


class Feature(BaseModel):
    type: Literal["Feature"]
    geometry: Geometry
    properties: StyleProperties | None = None


class FeatureCollection(BaseModel):
    type: Literal["FeatureCollection"]
    features: Annotated[list[Feature], Field(min_length=1, max_length=MAX_GEOJSON_FEATURES)]


OVERLAY_DESCRIPTION = (
    "A geometry overlay drawn on the map, in {lat, lng} coordinate order (NOT GeoJSON's native "
    "[lng, lat]; converted internally). Accepts a bare Point/LineString/Polygon/MultiPoint/"
    "MultiLineString/MultiPolygon, or a Feature/FeatureCollection wrapping one with styling "
    "properties (marker for points; stroke-color/stroke-width/stroke-opacity for lines; "
    "fill-color/fill-opacity for polygons). GeometryCollection is not supported. Compose it from "
    "other tools' output (neshan_buffer rings, neshan_decode_polyline points, search coordinates) "
    f"rather than hand-assembling it. Capped at {MAX_GEOJSON_FEATURES} features, "
    f"{MAX_GEOJSON_COORDINATES} coordinates and {MAX_GEOJSON_STRING_LENGTH} characters once "
    "serialized: it travels to Neshan in a GET query string, so keep overlays small."
)


class Overlay(BaseModel):
    """Wrapper that validates the overlay union plus its size caps."""

    root: Annotated[
        PointGeometry
        | LineStringGeometry
        | PolygonGeometry
        | MultiPointGeometry
        | MultiLineStringGeometry
        | MultiPolygonGeometry
        | Feature
        | FeatureCollection,
        Field(discriminator="type"),
    ]

    @model_validator(mode="after")
    def _check_caps(self) -> Overlay:
        features = len(self.root.features) if isinstance(self.root, FeatureCollection) else 1
        if features > MAX_GEOJSON_FEATURES:
            raise ValueError(
                f"geojson overlay has {features} features, exceeding the maximum of "
                f"{MAX_GEOJSON_FEATURES}."
            )
        coordinates = _count(self.root)
        if coordinates > MAX_GEOJSON_COORDINATES:
            raise ValueError(
                f"geojson overlay has {coordinates} coordinates, exceeding the maximum of "
                f"{MAX_GEOJSON_COORDINATES}."
            )
        length = len(self.to_json())
        if length > MAX_GEOJSON_STRING_LENGTH:
            raise ValueError(
                f"geojson overlay serializes to {length} characters, exceeding the maximum of "
                f"{MAX_GEOJSON_STRING_LENGTH}. Simplify the geometry (fewer points, lower "
                "coordinate precision)."
            )
        return self

    def to_geojson(self) -> dict[str, Any]:
        return _convert(self.root)

    def to_json(self) -> str:
        return json.dumps(self.to_geojson(), separators=(",", ":"))


def _count(node: Any) -> int:
    if isinstance(node, Point):
        return 1
    if isinstance(node, list):
        return sum(_count(item) for item in node)
    if isinstance(node, FeatureCollection):
        return sum(_count(feature) for feature in node.features)
    if isinstance(node, Feature):
        return _count(node.geometry)
    return _count(node.coordinates)


def _positions(node: Any) -> Any:
    if isinstance(node, Point):
        return [node.lng, node.lat]
    return [_positions(item) for item in node]


def _convert(node: Any) -> dict[str, Any]:
    if isinstance(node, FeatureCollection):
        return {"type": "FeatureCollection", "features": [_convert(f) for f in node.features]}
    if isinstance(node, Feature):
        properties = (
            node.properties.model_dump(by_alias=True, exclude_none=True) if node.properties else {}
        )
        return {"type": "Feature", "geometry": _convert(node.geometry), "properties": properties}
    return {"type": node.type, "coordinates": _positions(node.coordinates)}


OverlayInput = Annotated[
    PointGeometry
    | LineStringGeometry
    | PolygonGeometry
    | MultiPointGeometry
    | MultiLineStringGeometry
    | MultiPolygonGeometry
    | Feature
    | FeatureCollection,
    Field(discriminator="type", description=OVERLAY_DESCRIPTION),
]
