"""Open-Meteo hourly forecast adapter with batching, caching and concurrency.

Units are requested as mph / inches, so wind is mph and rain/snow are inches
per hour (hourly values). Snowfall is reported by Open-Meteo as snow depth
(inches) per hour; it is used directly as the plan's snow rate.
"""
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.core.cache import cache

from .errors import AnalysisError
from .http import request_json

log = logging.getLogger(__name__)
URL = "https://api.open-meteo.com/v1/forecast"
BATCH_SIZE = 40  # locations per request (keeps URLs short)
MAX_WORKERS = 5
CACHE_SECONDS = 30 * 60
MAX_FORECAST_GAP = timedelta(minutes=90)  # farther than this from an hour = unavailable


@dataclass(frozen=True)
class HourWeather:
    time: datetime  # forecast timestamp, UTC
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


def _key(lat: float, lon: float) -> tuple:
    # 0.1 deg (~7 mi) is about the forecast model's resolution, and Open-Meteo bills every
    # location as one call, so alternative routes on the same road share entries.
    return round(lat, 1), round(lon, 1)


def _cache_key(k: tuple) -> str:
    return f"weather:{k[0]:.1f}:{k[1]:.1f}"


def _parse(location: dict) -> dict:
    h = location["hourly"]
    out = {}
    for t, w, r, s in zip(h["time"], h["wind_speed_10m"], h["rain"], h["snowfall"]):
        if None in (w, r, s):
            continue
        ts = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
        out[ts] = HourWeather(ts, w, r, s)
    return out


def _fetch_batch(keys: list) -> dict:
    data = request_json("GET", URL, provider="Open-Meteo", params={
        "latitude": ",".join(str(k[0]) for k in keys),
        "longitude": ",".join(str(k[1]) for k in keys),
        "hourly": "wind_speed_10m,rain,snowfall",
        "wind_speed_unit": "mph", "precipitation_unit": "inch", "timezone": "UTC",
        "forecast_days": min(16, settings.FORECAST_WINDOW_DAYS + 3),
    })
    locations = data if isinstance(data, list) else [data]
    return {k: _parse(loc) for k, loc in zip(keys, locations)}


def fetch_forecasts(points: list):
    """Return ({rounded (lat, lon): {hour: HourWeather} or None}, failed_error_or_None).

    A point is None when its batch failed. If every batch fails, the first
    error is raised so callers don't present an analysis with no weather at all.
    """
    keys = list(dict.fromkeys(_key(lat, lon) for lat, lon in points))
    result, missing = {}, []
    for k in keys:
        hit = cache.get(_cache_key(k))
        if hit is None:
            missing.append(k)
        else:
            result[k] = hit
    batches = [missing[i:i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
    errors = []

    def run(batch):
        try:
            return batch, _fetch_batch(batch), None
        except AnalysisError as exc:
            return batch, None, exc

    if batches:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            for batch, got, err in pool.map(run, batches):
                if err:
                    errors.append(err)
                    result.update({k: None for k in batch})
                else:
                    for k, series in got.items():
                        cache.set(_cache_key(k), series, CACHE_SECONDS)
                        result[k] = series
    if errors and len(errors) == len(batches) and not any(v for v in result.values()):
        raise errors[0]
    return result, (errors[0] if errors else None)


def weather_at(series, eta: datetime):
    """Forecast hour nearest to eta, or None if missing or too far away."""
    if not series:
        return None
    eta = eta.astimezone(timezone.utc)
    hour = (eta + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
    hit = series.get(hour)
    return hit if hit and abs(hit.time - eta) <= MAX_FORECAST_GAP else None


def lookup(forecasts: dict, lat: float, lon: float):
    return forecasts.get(_key(lat, lon))


def unique_points(points: list) -> list:
    """One point per ~7 mile cell, so overlapping routes don't duplicate samples."""
    return list({_key(lat, lon): (lat, lon) for lat, lon in reversed(points)}.values())[::-1]
