"""Forecast-risk frames for the map heatmap (pure; no Django or providers).

Reduced-scope design from docs/PLAN.md section 9: one risk level per sampled
route point per forecast hour. Points are the routes' checkpoints, not a
corridor grid, so the layer shows risk around sampled points, not radar.
"""
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional, Sequence

from .risk import assess_checkpoint

HOURS = 48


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
