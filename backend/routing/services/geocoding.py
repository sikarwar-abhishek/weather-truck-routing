from dataclasses import dataclass

from django.conf import settings

from .errors import GeocodingFailed, UpstreamError
from .http import request_json

URL = "https://api.heigit.org/pelias/v1/search"  # api.openrouteservice.org is shut down (410)


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float


def geocode(text: str) -> Place:
    if not settings.ROUTING_API_KEY:
        raise UpstreamError("Routing provider API key is not configured.")
    data = request_json(
        "GET", URL, provider="OpenRouteService",
        params={"api_key": settings.ROUTING_API_KEY, "text": text, "size": 1, "boundary.country": "USA"},
    )
    features = data.get("features") or []
    if not features:
        raise GeocodingFailed(f"Could not find a US location matching '{text}'.")
    lon, lat = features[0]["geometry"]["coordinates"][:2]
    return Place(features[0]["properties"].get("label", text), lat, lon)
