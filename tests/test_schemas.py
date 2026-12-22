"""Input validation in the Pydantic schemas."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from neshan_mcp.schemas.common import validate_pairs
from neshan_mcp.schemas.routing import (
    HistoricalDirectionInput,
    IsochroneInput,
    MatrixInput,
    TspInput,
)
from neshan_mcp.schemas.search import GeocodePlusInput, SearchInput
from neshan_mcp.schemas.vrp import VRPInput


@pytest.mark.parametrize(
    ("points", "error"),
    [
        ([], "at least 1"),
        ([[1.0]], "expected [lat, lng]"),
        ([[1.0, 2.0, 3.0]], "expected [lat, lng]"),
        ([[91.0, 0.0]], "lat out of range"),
        ([[0.0, -181.0]], "lng out of range"),
    ],
)
def test_validate_pairs_rejects(points, error):
    with pytest.raises(ValueError, match=error.replace("[", r"\[").replace("]", r"\]")):
        validate_pairs(points, field="p")


def test_validate_pairs_minimum():
    with pytest.raises(ValueError, match="at least 2"):
        validate_pairs([[1, 2]], field="p", minimum=2)
    assert validate_pairs([[1, 2], [3, 4]], field="p", minimum=2) == [[1, 2], [3, 4]]


def test_tsp_needs_two_waypoints():
    with pytest.raises(ValidationError):
        TspInput(waypoints=[[35.7, 51.4]])


def test_matrix_validates_both_sides():
    with pytest.raises(ValidationError, match="destinations"):
        MatrixInput(origins=[[35.7, 51.4]], destinations=[[100, 0]])


@pytest.mark.parametrize(
    "value", ["2026-12-22 08:00", "2026-12-22T8:00:00", "tomorrow", "2026-13-01T08:00"]
)
def test_historical_date_time_format(value):
    with pytest.raises(ValidationError, match="YYYY-MM-DDThh:mm"):
        HistoricalDirectionInput(
            origin_lat=35.7,
            origin_lng=51.4,
            dest_lat=35.8,
            dest_lng=51.5,
            routing_type="DepartAt",
            date_time=value,
        )


def test_isochrone_requires_distance_or_time():
    with pytest.raises(ValidationError, match="distance"):
        IsochroneInput(lat=35.7, lng=51.4)
    assert IsochroneInput(lat=35.7, lng=51.4, time=10).time == 10


def test_isochrone_bounds():
    with pytest.raises(ValidationError):
        IsochroneInput(lat=35.7, lng=51.4, distance=0)
    with pytest.raises(ValidationError):
        IsochroneInput(lat=35.7, lng=51.4, time=5, denoise=1.5)


def test_search_bound_must_be_complete():
    with pytest.raises(ValidationError, match="bound requires"):
        SearchInput(term="x", lat=35.7, lng=51.4, sw_lat=35.6)


def test_search_payload():
    payload = SearchInput(
        term="کافه",
        lat=35.7,
        lng=51.4,
        sw_lat=35.6,
        sw_lng=51.3,
        ne_lat=35.8,
        ne_lng=51.5,
        layer_slug="food",
    ).to_payload()
    assert payload == {
        "term": "کافه",
        "center": {"latitude": 35.7, "longitude": 51.4},
        "bound": {
            "southWest": {"latitude": 35.6, "longitude": 51.3},
            "northEast": {"latitude": 35.8, "longitude": 51.5},
        },
        "layerSlug": "food",
    }


def test_search_term_cannot_be_empty():
    with pytest.raises(ValidationError):
        SearchInput(term="", lat=35.7, lng=51.4)


def test_geocode_plus_pairs():
    with pytest.raises(ValidationError, match="bias_lat and bias_lng"):
        GeocodePlusInput(address="x", bias_lat=35.7)
    payload = GeocodePlusInput(
        address="x", city="Tehran", bias_lat=35.7, bias_lng=51.4
    ).to_payload()
    assert payload == {
        "address": "x",
        "city": "Tehran",
        "location": {"latitude": 35.7, "longitude": 51.4},
    }


def test_vrp_dumps_time_window_alias():
    data = VRPInput(
        vehicles=[{"id": 1, "capacity": 10, "timeWindow": {"from": "06:00:00", "to": "18:00:00"}}],
        jobs=[{"id": "j1", "location": {"latitude": 35.7, "longitude": 51.4}}],
        depot={"latitude": 35.7, "longitude": 51.4},
    )
    body = data.model_dump(by_alias=True, exclude_none=True)
    assert body["vehicles"][0]["timeWindow"] == {"from": "06:00:00", "to": "18:00:00"}
    assert "startLocation" not in body["vehicles"][0]


def test_vrp_is_snake_case_in_python_and_camel_case_on_the_wire():
    data = VRPInput(
        vehicles=[{"id": 1, "capacity": 5, "timeWindow": {"from": "06:00:00", "to": "18:00:00"}}],
        jobs=[{"id": 1, "location": {"latitude": 35.7, "longitude": 51.4}, "setUpTime": 30}],
        depot={"latitude": 35.7, "longitude": 51.4},
        plan_time=2000,
        use_traffic_multiplier=True,
    )
    assert data.vehicles[0].time_window.from_time == "06:00:00"
    assert data.jobs[0].set_up_time == 30
    body = data.model_dump(by_alias=True, exclude_none=True)
    assert body["planTime"] == 2000
    assert body["useTrafficMultiplier"] is True
    assert body["jobs"][0]["setUpTime"] == 30
    assert body["jobs"][0]["timeWindows"] == []
    assert not any("_" in key for key in body)


def test_vrp_accepts_snake_case_input_too():
    vehicle = {"id": 1, "capacity": 5, "time_window": {"from_time": "06:00:00", "to": "18:00:00"}}
    data = VRPInput(vehicles=[vehicle], jobs=[], depot={"latitude": 0, "longitude": 0})
    assert data.model_dump(by_alias=True)["vehicles"][0]["timeWindow"]["from"] == "06:00:00"
