"""Pure geometry: distance-based checkpoints, mile spans and ETAs.

Coordinates are GeoJSON order (lon, lat). Distances are geodesic (haversine)
along the route polyline, never origin-to-destination straight lines.
"""
from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_MILES = 3958.7613
_EPS = 0.01  # miles; a mark this close to the destination is the destination


@dataclass(frozen=True)
class Checkpoint:
    distance_miles: float  # route-relative distance from origin
    lon: float
    lat: float
    segment_index: int  # geometry vertex just before this point
    span_miles: float  # route miles this checkpoint represents
    eta: datetime


def haversine_miles(a: tuple[float, float], b: tuple[float, float]) -> float:
    (lon1, lat1), (lon2, lat2) = a, b
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    h = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(h))


def cumulative_miles(coords: list[tuple[float, float]]) -> list[float]:
    out = [0.0]
    for a, b in zip(coords, coords[1:]):
        out.append(out[-1] + haversine_miles(a, b))
    return out


def _point_at(coords, cum, d):
    """Interpolate the position d miles along the route; returns (lon, lat, segment_index)."""
    i = min(bisect_right(cum, d) - 1, len(coords) - 2)
    seg = cum[i + 1] - cum[i]
    t = 0.0 if seg <= 0 else (d - cum[i]) / seg
    (lon1, lat1), (lon2, lat2) = coords[i], coords[i + 1]
    return lon1 + (lon2 - lon1) * t, lat1 + (lat2 - lat1) * t, i


def _marks(total: float, interval: float) -> list[float]:
    marks = []
    d = 0.0
    while d < total - _EPS:
        marks.append(d)
        d += interval
    marks.append(total)  # destination, never duplicated
    return marks


def generate_checkpoints(
    coords: list[tuple[float, float]],
    interval_miles: float,
    departure: datetime,
    duration_minutes: float,
) -> list[Checkpoint]:
    """Checkpoints at 0, interval, 2*interval ... plus the destination.

    Each checkpoint owns the stretch of route nearer to it than to its
    neighbours (boundaries at midpoints, clipped to the route ends), so spans
    always sum to the route length and a short final leg is not overweighted.

    shortcut: ETA assumes constant average speed (duration scaled by distance);
    upgrade to per-segment provider durations if accuracy matters.
    """
    if len(coords) < 2:
        raise ValueError("A route needs at least two coordinates.")
    if interval_miles <= 0 or duration_minutes < 0:
        raise ValueError("Interval must be positive and duration non-negative.")
    cum = cumulative_miles(coords)
    total = cum[-1]
    if total <= 0:
        raise ValueError("Route has zero length.")

    marks = _marks(total, interval_miles)
    bounds = [0.0] + [(a + b) / 2 for a, b in zip(marks, marks[1:])] + [total]
    result = []
    for k, d in enumerate(marks):
        lon, lat, seg = _point_at(coords, cum, d)
        eta = departure + timedelta(minutes=duration_minutes * d / total)
        result.append(Checkpoint(d, lon, lat, seg, bounds[k + 1] - bounds[k], eta))
    return result
