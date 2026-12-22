"""Input and output schemas for the search domain (search, reverse, geocode, layers)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator

from neshan_mcp.schemas.common import Latitude, LatLng, Longitude, NeshanLinks, OutputModel


class SearchInput(LatLng):
    term: str = Field(min_length=1)
    sw_lat: Latitude | None = None
    sw_lng: Longitude | None = None
    ne_lat: Latitude | None = None
    ne_lng: Longitude | None = None
    layer_slug: str | None = None

    @model_validator(mode="after")
    def _check_bound_pair(self):
        bound = (self.sw_lat, self.sw_lng, self.ne_lat, self.ne_lng)
        if any(v is not None for v in bound) and any(v is None for v in bound):
            raise ValueError("bound requires sw_lat, sw_lng, ne_lat, ne_lng together")
        return self

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "term": self.term,
            "center": {"latitude": self.lat, "longitude": self.lng},
        }
        if self.sw_lat is not None:
            payload["bound"] = {
                "southWest": {"latitude": self.sw_lat, "longitude": self.sw_lng},
                "northEast": {"latitude": self.ne_lat, "longitude": self.ne_lng},
            }
        if self.layer_slug:
            payload["layerSlug"] = self.layer_slug
        return payload


class ReverseInput(LatLng):
    pass


class GeocodeInput(BaseModel):
    address: str = Field(min_length=1)


class GeocodePlusInput(BaseModel):
    address: str = Field(min_length=1)
    city: str | None = None
    province: str | None = None
    bias_lat: Latitude | None = None
    bias_lng: Longitude | None = None
    sw_lat: Latitude | None = None
    sw_lng: Longitude | None = None
    ne_lat: Latitude | None = None
    ne_lng: Longitude | None = None

    @model_validator(mode="after")
    def _check_pairs(self):
        if (self.bias_lat is None) != (self.bias_lng is None):
            raise ValueError("bias_lat and bias_lng must be provided together")
        extent = (self.sw_lat, self.sw_lng, self.ne_lat, self.ne_lng)
        if any(v is not None for v in extent) and any(v is None for v in extent):
            raise ValueError("extent requires sw_lat, sw_lng, ne_lat, ne_lng together")
        return self

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"address": self.address}
        if self.city:
            payload["city"] = self.city
        if self.province:
            payload["province"] = self.province
        if self.bias_lat is not None and self.bias_lng is not None:
            payload["location"] = {"latitude": self.bias_lat, "longitude": self.bias_lng}
        if self.sw_lat is not None:
            payload["extent"] = {
                "southWest": {"latitude": self.sw_lat, "longitude": self.sw_lng},
                "northEast": {"latitude": self.ne_lat, "longitude": self.ne_lng},
            }
        return payload


# --- Outputs ---------------------------------------------------------------

AMBIGUOUS_DESCRIPTION = (
    "True whenever more than one candidate is returned. These are ranked, not "
    "disambiguated: never silently treat items[0] as the answer; ask the user or use "
    "other context to pick among them."
)


class SearchItem(OutputModel):
    title: str | None = None
    address: str | None = None
    category: str | None = None
    lat: float | None = None
    lng: float | None = None
    distance: int | float | None = Field(
        default=None, description="Distance from the search center."
    )
    poi_hash: str | None = Field(
        default=None,
        description="Pass to neshan_get_point_by_hash to fetch this place's phone number, "
        "website, category and more.",
    )
    verified_details_available: bool = Field(
        description="false means Neshan has no verified detail record for this place. It does "
        "NOT mean the place is closed, removed, or wrong. Never drop a result because this is "
        "false; surface it with the caveat that details are unverified."
    )
    neshan_links: NeshanLinks | None = Field(
        default=None, description="Deeplinks opening this place in a Neshan client."
    )


class SearchOutput(OutputModel):
    items: list[SearchItem]
    is_ambiguous: bool = Field(description=AMBIGUOUS_DESCRIPTION)


class GeocodeCandidate(OutputModel):
    lat: float | None = None
    lng: float | None = None
    province: str | None = None
    city: str | None = None
    neighbourhood: str | None = None
    unmatched_term: str | None = Field(
        default=None, description="Portion of the input address Neshan could not match, if any."
    )
    neshan_links: NeshanLinks | None = None


class GeocodeOutput(OutputModel):
    items: list[GeocodeCandidate]
    is_ambiguous: bool = Field(description=AMBIGUOUS_DESCRIPTION)


class ReverseGeocodeOutput(OutputModel):
    formatted_address: str | None = None
    route_name: str | None = None
    route_type: str | None = None
    neighbourhood: str | None = None
    city: str | None = None
    province: str | None = None
    county: str | None = None
    district: str | None = None
    village: str | None = None
    place: str | None = None
    municipality_zone: str | None = None
    in_traffic_zone: bool | None = Field(
        default=None, description="Inside the central traffic zone (طرح ترافیک)."
    )
    in_odd_even_zone: bool | None = Field(
        default=None, description="Inside the odd/even plate zone (زوج و فرد)."
    )
    neshan_links: NeshanLinks = Field(description="Deeplinks opening this coordinate in Neshan.")


class SearchLayer(OutputModel):
    slug: str
    title_fa: str
    title_en: str


class SearchLayersOutput(OutputModel):
    version: int = Field(description="Bumped whenever the slug set changes.")
    layers: list[SearchLayer]
