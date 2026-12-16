import pytest
from django.core.cache import cache

from routing.services.errors import UpstreamError
from routing.services.geocoding import Place
from .helpers import hourly_series, make_route


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()


@pytest.fixture
def pipeline(monkeypatch):
    """Mock all providers. Returns a dict of knobs the test may change."""
    from routing.services import analysis

    state = {
        "routes": [make_route(0.0), make_route(0.5, 115, 125), make_route(1.0, 120, 130)],
        "wind_by_lon": {0.0: 50.0, 0.5: 40.0, 1.0: 10.0},  # NO_TRAVEL, HIGH, LOW at 38,000 lb
        "weather_error": None,
        "partial_fail_lons": set(),
        "geocode_error": None,
    }

    def fake_geocode(text):
        if state["geocode_error"]:
            raise state["geocode_error"]
        return Place(text, 40.0, 0.0) if "Denver" in text else Place(text, 41.6, 0.0)

    def fake_routes(origin, dest):
        return state["routes"]

    def fake_forecasts(points):
        if state["weather_error"]:
            raise state["weather_error"]
        out = {}
        for lat, lon in points:
            k = (round(lat, 1), round(lon, 1))
            # Corridor points sit beside the road: treat them as belonging to the nearest route.
            route_lon = min(state["wind_by_lon"], key=lambda x: abs(x - lon))
            out[k] = None if route_lon in state["partial_fail_lons"] else hourly_series(wind=state["wind_by_lon"][route_lon])
        return out, None

    monkeypatch.setattr(analysis, "geocode", fake_geocode)
    monkeypatch.setattr(analysis, "get_routes", fake_routes)
    monkeypatch.setattr(analysis, "fetch_forecasts", fake_forecasts)
    state["UpstreamError"] = UpstreamError
    return state
