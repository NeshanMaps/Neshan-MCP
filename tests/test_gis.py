"""Local GIS computations, checked against known values (turf.js gives the same)."""

from __future__ import annotations

import pytest
from fastmcp.exceptions import ToolError

from neshan_mcp import handlers
from neshan_mcp.schemas.common import Point
from neshan_mcp.services import gis

TEHRAN = (35.6892, 51.389)
MASHHAD = (36.2605, 59.6168)
SQUARE = [(0, 0), (0, 1), (1, 1), (1, 0)]


def _p(pair):
    return Point(lat=pair[0], lng=pair[1])


def test_haversine():
    assert gis.haversine_m(TEHRAN, MASHHAD) == pytest.approx(742_892, rel=1e-4)
    assert gis.haversine_m(TEHRAN, TEHRAN) == 0


@pytest.mark.parametrize(
    ("to", "expected"), [((1, 0), 0), ((0, 1), 90), ((-1, 0), 180), ((0, -1), -90)]
)
def test_bearing_cardinal_directions(to, expected):
    assert gis.bearing_deg((0, 0), to) == pytest.approx(expected, abs=1e-9)


def test_area_of_one_degree_square_matches_turf():
    assert gis.area_m2(SQUARE) == pytest.approx(12_391_399_902, rel=1e-6)
    assert gis.area_m2([*SQUARE, SQUARE[0]]) == gis.area_m2(SQUARE)


def test_polygon_needs_three_points():
    with pytest.raises(ValueError, match="at least 3"):
        gis.area_m2(SQUARE[:2])


def test_points_within_includes_boundary():
    assert gis.points_within([(0.5, 0.5), (2, 2), (0, 0.5)], SQUARE) == [0, 2]


def test_bbox_and_nearest():
    assert gis.bbox([TEHRAN, MASHHAD]) == ((35.6892, 51.389), (36.2605, 59.6168))
    index, meters = gis.nearest(TEHRAN, [MASHHAD, (35.7, 51.4)])
    assert index == 1 and meters < 2000


def test_point_buffer_is_a_circle_of_the_radius():
    (ring,) = gis.buffer([TEHRAN], 1000)
    assert ring[0] == pytest.approx(ring[-1])
    for p in ring:
        assert gis.haversine_m(TEHRAN, p) == pytest.approx(1000, abs=0.5)


def test_line_buffer_contains_the_line():
    line = [(35.70, 51.40), (35.71, 51.42)]
    (ring,) = gis.buffer(line, 200)
    assert gis.points_within([(35.705, 51.41)], ring) == [0]
    assert gis.points_within([(35.73, 51.41)], ring) == []


def test_decode_caps_and_errors():
    assert gis.decode("_p~iF~ps|U") == [(38.5, -120.2)]
    with pytest.raises(ValueError, match="not a valid polyline"):
        gis.decode("_p~iF~")
    with pytest.raises(ValueError, match="exceeding the maximum"):
        gis.decode("??" * (gis.MAX_DECODED_POINTS + 1))


async def test_handlers_convert_units():
    km = await handlers.handle_distance(_p(TEHRAN), _p(MASHHAD), "kilometers")
    assert km.distance == pytest.approx(742.892, rel=1e-4)
    area = await handlers.handle_area([_p(p) for p in SQUARE], "square_kilometers")
    assert area.area == pytest.approx(12_391.4, rel=1e-5)
    rings = await handlers.handle_buffer([_p(TEHRAN)], 1, "kilometers")
    assert gis.haversine_m(TEHRAN, (rings.rings[0][0].lat, rings.rings[0][0].lng)) == (
        pytest.approx(1000, abs=0.5)
    )


async def test_points_within_polygon_returns_indices():
    result = await handlers.handle_points_within_polygon(
        [_p((0.5, 0.5)), _p((5, 5))], [_p(p) for p in SQUARE]
    )
    assert result.indices == [0]
    assert result.points == [_p((0.5, 0.5))]


async def test_handler_errors_are_tool_errors():
    with pytest.raises(ToolError, match="not a valid polyline"):
        await handlers.handle_decode_polyline("_p~iF~", 5)
