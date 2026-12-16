from datetime import datetime, timedelta, timezone

import pytest

from routing.services import weather
from routing.services.errors import ProviderRateLimited, UpstreamError


def location(wind=7.0, hours=3):
    return {"hourly": {
        "time": [f"2026-12-15T{h:02d}:00" for h in range(hours)],
        "wind_speed_10m": [wind] * hours, "rain": [0.1] * hours, "snowfall": [0.0] * hours,
    }}


def fake_request(calls, fail_when=None):
    def fake(method, url, *, provider, params):
        calls.append(params)
        if fail_when and fail_when(params):
            raise UpstreamError("down")
        n = len(params["latitude"].split(","))
        return [location(wind=float(i)) for i in range(n)] if n > 1 else location()
    return fake


def test_requests_mph_inch_and_dedupes_rounded_points(monkeypatch):
    calls = []
    monkeypatch.setattr(weather, "request_json", fake_request(calls))
    result, err = weather.fetch_forecasts([(39.7412, -104.9901), (39.7449, -104.9873), (39.1, -94.58)])
    assert err is None and len(result) == 2  # first two round to the same 0.1 deg cell
    p = calls[0]
    assert p["wind_speed_unit"] == "mph" and p["precipitation_unit"] == "inch" and p["timezone"] == "UTC"
    assert p["latitude"] == "39.7,39.1"


def test_second_call_served_from_cache(monkeypatch):
    calls = []
    monkeypatch.setattr(weather, "request_json", fake_request(calls))
    weather.fetch_forecasts([(39.74, -104.99)])
    weather.fetch_forecasts([(39.74, -104.99)])
    assert len(calls) == 1


def test_batches_large_requests(monkeypatch):
    calls = []
    monkeypatch.setattr(weather, "request_json", fake_request(calls))
    pts = [(30 + i * 0.1, -100.0) for i in range(weather.BATCH_SIZE + 5)]
    result, _ = weather.fetch_forecasts(pts)
    assert len(calls) == 2 and len(result) == len(pts)


def test_partial_failure_marks_points_unavailable(monkeypatch):
    calls = []
    pts = [(30 + i * 0.1, -100.0) for i in range(weather.BATCH_SIZE + 5)]
    first = f"{round(pts[0][0], 1)}"
    monkeypatch.setattr(weather, "request_json",
                        fake_request(calls, fail_when=lambda p: p["latitude"].startswith(first)))
    result, err = weather.fetch_forecasts(pts)
    assert err is not None
    assert sum(v is None for v in result.values()) == weather.BATCH_SIZE
    assert sum(v is not None for v in result.values()) == 5


def test_total_failure_raises(monkeypatch):
    def boom(*a, **k):
        raise ProviderRateLimited("slow down")
    monkeypatch.setattr(weather, "request_json", boom)
    with pytest.raises(ProviderRateLimited):
        weather.fetch_forecasts([(39.74, -104.99)])


def test_weather_at_nearest_hour_and_gap():
    series = weather._parse(location())
    eta = datetime(2026, 12, 15, 1, 20, tzinfo=timezone.utc)
    assert weather.weather_at(series, eta).time.hour == 1
    assert weather.weather_at(series, eta + timedelta(minutes=20)).time.hour == 2  # 1:40 -> 2:00
    assert weather.weather_at(series, datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc)) is None  # past range
    assert weather.weather_at(None, eta) is None


def test_null_values_skipped():
    loc = location()
    loc["hourly"]["wind_speed_10m"][1] = None
    assert len(weather._parse(loc)) == 2
