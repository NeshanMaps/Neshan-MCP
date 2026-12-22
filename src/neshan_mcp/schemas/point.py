"""Input and output schemas for the point domain (place details by poiHash)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from neshan_mcp.schemas.common import NeshanLinks, OutputModel


class PointInput(BaseModel):
    hash: str = Field(min_length=1, max_length=512)


class PlaceCategory(OutputModel):
    slug: str | None = Field(default=None, description='Search layer slug, e.g. "town_square".')
    title: str | None = Field(default=None, description='Category name in Persian, e.g. "میدان".')
    icon_url: str | None = None


class PlaceDetailsOutput(OutputModel):
    name: str | None = None
    address: str | None = None
    phone_number: str | None = None
    website: str | None = None
    category: PlaceCategory | None = None
    lat: float | None = None
    lng: float | None = None
    social_networks: list[Any] | None = Field(
        default=None,
        description="Social network links as the upstream returns them; omitted when there are "
        "none.",
    )
    neshan_links: NeshanLinks | None = Field(
        default=None, description="Deeplinks opening this place in a Neshan client."
    )
