"""Interactive map HTML: polyline decoding, escaping, output file."""

from __future__ import annotations

import os

import pytest

from neshan_mcp.handlers import map_view as map_view_handler
from neshan_mcp.schemas.map_view import MapViewInput
from neshan_mcp.services.map_view import (
    _auto_center,
    _js_string,
    generate_map_html,
)
from neshan_mcp.utils.polyline import decode_polyline

# Reference vector from Google's encoded polyline documentation.
GOOGLE_POLYLINE = "_p~iF~ps|U_ulLnnqC_mqNvxq`@"
GOOGLE_POINTS = [[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]]


def test_decode_polyline_reference_vector():
    decoded = decode_polyline(GOOGLE_POLYLINE)
    assert len(decoded) == len(GOOGLE_POINTS)
    for got, want in zip(decoded, GOOGLE_POINTS, strict=True):
        assert got == pytest.approx(want)


def test_decode_empty_polyline():
    assert decode_polyline("") == []


def test_js_string_cannot_close_script_tag():
    encoded = _js_string("</script><script>alert(1)</script>")
    assert "</script>" not in encoded
    assert encoded.startswith('"') and encoded.endswith('"')


def test_auto_center_uses_all_points():
    data = MapViewInput(markers=[{"lat": 35.0, "lng": 51.0}, {"lat": 36.0, "lng": 52.0}])
    lat, lng, zoom = _auto_center(data)
    assert (lat, lng) == (35.5, 51.5)
    assert 2 <= zoom <= 16


def test_auto_center_without_points_keeps_input():
    assert _auto_center(MapViewInput(center_lat=30.0, center_lng=50.0, zoom=7)) == (30.0, 50.0, 7)


def test_bad_polyline_is_skipped_not_fatal():
    html = generate_map_html(MapViewInput(routes=[{"encoded_polyline": "~"}]))
    assert "<html" in html.lower()


def test_marker_label_is_html_escaped():
    html = generate_map_html(
        MapViewInput(markers=[{"lat": 35.7, "lng": 51.4, "label": "<img src=x onerror=1>"}])
    )
    assert "<img src=x" not in html
    assert "&lt;img src=x" in html


async def test_handler_writes_file_to_output_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(map_view_handler, "_OUTPUT_DIR", str(tmp_path))
    result = await map_view_handler.handle_map_view(
        center_lat=35.7,
        center_lng=51.4,
        zoom=12,
        markers=[{"lat": 35.7, "lng": 51.4, "label": "A"}],
        routes=[{"encoded_polyline": GOOGLE_POLYLINE}],
        title="t",
        show_traffic=False,
        show_poi=True,
        map_key="",
    )
    path = result["file_path"]
    assert os.path.dirname(path) == str(tmp_path)
    assert os.path.isfile(path)
    assert result["markers_count"] == 1 and result["routes_count"] == 1
    assert result["note"]  # warns that no Web SDK key was given


async def test_handler_note_empty_with_map_key(tmp_path, monkeypatch):
    monkeypatch.setattr(map_view_handler, "_OUTPUT_DIR", str(tmp_path))
    result = await map_view_handler.handle_map_view(
        center_lat=35.7,
        center_lng=51.4,
        zoom=12,
        markers=None,
        routes=None,
        title="t",
        show_traffic=False,
        show_poi=True,
        map_key="web-key",
    )
    # trim_response drops nothing here: note is "" (not None).
    assert result["note"] == ""
    with open(result["file_path"], encoding="utf-8") as f:
        assert "web-key" in f.read()
