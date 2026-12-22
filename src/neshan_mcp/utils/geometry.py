"""Generic trimming of bulky GeoJSON geometry for response_detail="compact"."""

from __future__ import annotations

from typing import Any


def _count_points(value: Any) -> int:
    if not isinstance(value, list):
        return 0
    if value and isinstance(value[0], int | float):
        return 1
    return sum(_count_points(item) for item in value)


def trim_bulky_geometry(value: Any) -> Any:
    """Replace every array-valued "coordinates" key with {omitted, point_count}.

    Used where the upstream response shape is not documented (isochrone): instead
    of assuming field names, this drops the one thing GeoJSON geometries reliably
    use and keeps everything else.
    """
    if isinstance(value, list):
        return [trim_bulky_geometry(item) for item in value]
    if not isinstance(value, dict):
        return value
    return {
        key: (
            {"omitted": True, "point_count": _count_points(val)}
            if key == "coordinates" and isinstance(val, list)
            else trim_bulky_geometry(val)
        )
        for key, val in value.items()
    }
