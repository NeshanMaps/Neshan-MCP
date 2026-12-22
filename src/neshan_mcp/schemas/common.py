"""Shared schema pieces: coordinate types, a lat/lng base model, pair validation.

Latitude/Longitude are reused in both Pydantic input schemas and MCP tool
signatures so the bounds reach the JSON schema an agent sees before calling a
tool, not just the validation error it gets back after.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated

from pydantic import BaseModel, Field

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
