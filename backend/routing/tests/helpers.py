from datetime import datetime, timedelta, timezone

from routing.services.routing import Route
from routing.services.weather import HourWeather


def make_route(lon, miles=110, minutes=120):
    """A straight north-going route at a given longitude (distinct lon = distinct route)."""
    return Route([(lon, 40 + i * 0.4) for i in range(5)], miles, minutes)


def hourly_series(wind=5.0, rain=0.0, snow=0.0):
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
    return {start + timedelta(hours=h): HourWeather(start + timedelta(hours=h), wind, rain, snow) for h in range(72)}
