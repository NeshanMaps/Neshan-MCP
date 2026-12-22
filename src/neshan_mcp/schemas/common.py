"""Shared schema pieces: coordinate types, pair validation, and output base models.

Latitude/Longitude are reused in both Pydantic input schemas and MCP tool
signatures so the bounds reach the JSON schema an agent sees before calling a
tool, not just the validation error it gets back after.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, Field, SerializerFunctionWrapHandler, model_serializer

Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


class LatLng(BaseModel):
    lat: Latitude
    lng: Longitude


def validate_pairs(points: Sequence[Sequence[float]], *, field: str, minimum: int = 1):
    """Validate a list of [lat, lng] pairs; raise ValueError on bad input."""
    if not points or len(points) < minimum:
        raise ValueError(f"{field}: at least {minimum} point(s) required")
    for i, p in enumerate(points):
        if len(p) != 2:
            raise ValueError(f"{field}[{i}]: expected [lat, lng]")
        lat, lng = p
        if not (-90 <= lat <= 90):
            raise ValueError(f"{field}[{i}].lat out of range: {lat}")
        if not (-180 <= lng <= 180):
            raise ValueError(f"{field}[{i}].lng out of range: {lng}")
    return points


# --- Shared tool input pieces ---------------------------------------------------

LatLngPair = Annotated[
    tuple[Latitude, Longitude], Field(description="A [lat, lng] coordinate pair.")
]

ResponseDetail = Literal["compact", "full"]
RESPONSE_DETAIL_DESCRIPTION = (
    'Controls how much geometry comes back. "compact" (default) drops polylines and other '
    "bulky geometry, keeping only summary fields. Nothing is cached server-side: if you need "
    'full geometry after a compact call, reissue the same request with response_detail "full".'
)


# --- Shared output models ----------------------------------------------------------


class OutputModel(BaseModel):
    """Base for tool results: fields that have no value are left out of the output."""

    # No return annotation on purpose: pydantic would use it as the serialization
    # JSON schema, replacing the model's own field schema in the tool's outputSchema.
    @model_serializer(mode="wrap")
    def _drop_none(self, handler: SerializerFunctionWrapHandler):
        return {key: value for key, value in handler(self).items() if value is not None}


class NeshanLinks(OutputModel):
    """Deeplinks that open a place or a route in a Neshan client."""

    android_web: str
    ios: str


class Point(OutputModel):
    """A {lat, lng} coordinate, used by the GIS tools and the static map overlay."""

    lat: Latitude
    lng: Longitude
