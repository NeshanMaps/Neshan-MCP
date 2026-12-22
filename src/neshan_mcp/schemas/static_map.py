"""Input and output schemas for the static map domain."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from neshan_mcp.schemas.common import Latitude, Longitude

# Valid `type` values for the /v5/static endpoint.
StaticMapType = Literal["day", "night"]

# Valid `type` values for the /v4/static/arc endpoint.
StaticMapArcType = Literal[
    "standard-day",
    "standard-night",
    "bright",
    "osm-bright",
    "neshan",
    "dreamy",
    "dreamy-gold",
    "pelak",
]


class StaticMapInput(BaseModel):
    lat: Latitude
    lng: Longitude
    zoom: int = Field(default=15, ge=1, le=20)
    width: int = Field(default=500, ge=16, le=2048)
    height: int = Field(default=500, ge=16, le=2048)
    map_type: StaticMapType = "day"
    marker: str | None = "red"
    geojson: str | None = Field(
        default=None, description="Overlay as serialized [lng, lat] GeoJSON (see Overlay)."
    )


class StaticMapOutput(BaseModel):
    image_resource_uri: str = Field(
        description="URI of the same render; read it with resources/read to fetch the PNG "
        "again. A resource_link content block points at it too, and the PNG itself comes as a "
        "separate image content block."
    )


class StaticMapArcInput(BaseModel):
    origin_lat: Latitude
    origin_lng: Longitude
    dest_lat: Latitude
    dest_lng: Longitude
    width: int = Field(default=600, ge=16, le=2000)
    height: int = Field(default=600, ge=16, le=1200)
    map_type: StaticMapArcType = "standard-night"
    dashed: bool = False
    color: str | None = None
    marker1_token: str | None = None
    marker2_token: str | None = None
