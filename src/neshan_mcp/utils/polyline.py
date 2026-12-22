"""Encoded polyline decoding (Google's algorithm), shared by map_view and the GIS tools."""

from __future__ import annotations


def decode_polyline(encoded: str, precision: int = 5) -> list[tuple[float, float]]:
    """Decode an encoded polyline into (lat, lng) pairs.

    Raises ValueError when the string is truncated or contains characters
    outside the polyline alphabet.
    """
    factor = 10**precision
    points: list[tuple[float, float]] = []
    index = lat = lng = 0
    length = len(encoded)
    while index < length:
        deltas = []
        for _ in range(2):
            result = shift = 0
            while True:
                if index >= length:
                    raise ValueError("encoded polyline is truncated")
                b = ord(encoded[index]) - 63
                index += 1
                if not 0 <= b < 64:
                    raise ValueError("encoded polyline contains an invalid character")
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            deltas.append(~(result >> 1) if result & 1 else result >> 1)
        lat += deltas[0]
        lng += deltas[1]
        points.append((lat / factor, lng / factor))
    return points
