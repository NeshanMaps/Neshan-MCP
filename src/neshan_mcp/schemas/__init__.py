"""Aggregated input schemas (mirrors schemas/index)."""

from .map import StaticMapInput
from .routing import (
    DirectionInput,
    HistoricalDirectionInput,
    IsochroneInput,
    MapMatchingInput,
    MatrixInput,
    TspInput,
)
from .search import GeocodeInput, GeocodePlusInput, ReverseInput, SearchInput
from .traffic import TrafficAnalyticsInput
from .vrp import VRPInput

__all__ = [
    "DirectionInput",
    "GeocodeInput",
    "GeocodePlusInput",
    "HistoricalDirectionInput",
    "IsochroneInput",
    "MapMatchingInput",
    "MatrixInput",
    "ReverseInput",
    "SearchInput",
    "StaticMapInput",
    "TrafficAnalyticsInput",
    "TspInput",
    "VRPInput",
]
