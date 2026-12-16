"""Forecast-risk frames for the map heatmap (pure; no Django or providers).

One risk level per sampled point per forecast hour. The sampled points form a
corridor: each route checkpoint plus, at every SIDE_EVERY-th checkpoint, a point
CORRIDOR_OFFSET_MILES to either side of the road, so the layer shows risk in a band around the trip. It is
forecast-model risk at sampled points, not radar or a continuous field.
"""
from datetime import datetime, timedelta, timezone
from math import cos, hypot, radians
from typing import Callable, Optional, Sequence

from .risk import assess_checkpoint

HOURS = 48
CORRIDOR_OFFSET_MILES = 15.0
SIDE_EVERY = 3  # side points only at every 3rd checkpoint: Open-Meteo bills per location
_MILES_PER_DEGREE = 69.0


def corridor_points(coords: Sequence[tuple[float, float]], checkpoints: Sequence) -> list[tuple[float, float]]:
    """(lat, lon) points: each checkpoint, plus one either side (perpendicular to the route) at every SIDE_EVERY-th."""
    out = []
    for i, cp in enumerate(checkpoints):
        out.append((cp.lat, cp.lon))
        if i % SIDE_EVERY:
            continue
        (lon0, lat0), (lon1, lat1) = coords[cp.segment_index], coords[cp.segment_index + 1]
        coslat = cos(radians(cp.lat)) or 1e-9
        dx, dy = (lon1 - lon0) * coslat, lat1 - lat0
        norm = hypot(dx, dy)
        if norm == 0:
            continue
        deg = CORRIDOR_OFFSET_MILES / _MILES_PER_DEGREE
        px, py = -dy / norm, dx / norm
        for sign in (1, -1):
            out.append((cp.lat + sign * py * deg, cp.lon + sign * px * deg / coslat))
    return out


def build_heatmap(
    points: Sequence[tuple[float, float]],
    series_for: Callable[[float, float], Optional[dict]],
    departure: datetime,
    load_lb: float,
    hours: int = HOURS,
) -> dict:
    """levels[h][i] is the overall Risk value (0-4) at point i, h hours after
    departure (floored to the hour), or None when that forecast is unavailable."""
    start = departure.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    all_series = [series_for(lat, lon) for lat, lon in points]
    levels = []
    for h in range(hours + 1):
        t = start + timedelta(hours=h)
        row = []
        for series in all_series:
            w = series.get(t) if series else None
            row.append(int(assess_checkpoint(w.wind_mph, w.rain_in_hr, w.snow_in_hr, load_lb).overall) if w else None)
        levels.append(row)
    return {
        "start_time": start.isoformat(),
        "hours": hours,
        "points": [{"lat": lat, "lon": lon} for lat, lon in points],
        "levels": levels,
    }
