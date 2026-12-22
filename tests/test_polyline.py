"""Encoded polyline decoding."""

from __future__ import annotations

import pytest

from neshan_mcp.utils.polyline import decode_polyline


def test_google_reference_vector():
    assert decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@") == [
        (38.5, -120.2),
        (40.7, -120.95),
        (43.252, -126.453),
    ]


def test_precision_six():
    assert decode_polyline("_izlhA~rlgdF", precision=6) == [(38.5, -120.2)]


@pytest.mark.parametrize("bad", ["_p~iF", "_p~iF~ps|", " "])
def test_invalid(bad):
    with pytest.raises(ValueError):
        decode_polyline(bad)
