"""OpenRouteService directions adapter (HGV profile).

ORS alternative routes may be unavailable for long trips (public-API distance
limits), so when native alternatives return fewer than three distinct routes
we ask again with different constraints and keep only distinct results.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from django.conf import settings

from .errors import AnalysisError, ProviderRejected, RoutesUnavailable, UpstreamError
from .geocoding import Place
from .http import request_json

URL = "https://api.heigit.org/openrouteservice/v2/directions/driving-hgv/geojson"
METERS_PER_MILE = 1609.344
MAX_ROUTES = 3
# Extra single-route requests tried (in order) when native alternatives fall short.
FALLBACK_AVOID = [["tollways"], ["highways"]]
SAME_ROUTE_OVERLAP = 0.9


@dataclass(frozen=True)
class Route:
    coords: list  # [(lon, lat), ...]
    distance_miles: float
    duration_minutes: float


def _call(origin: Place, dest: Place, extra: dict) -> list:
    if not settings.ROUTING_API_KEY:
        raise UpstreamError("Routing provider API key is not configured.")
    body = {"coordinates": [[origin.lon, origin.lat], [dest.lon, dest.lat]], "geometry_simplify": True, **extra}
    data = request_json(
        "POST", URL, provider="OpenRouteService",
        headers={"Authorization": settings.ROUTING_API_KEY}, json=body,
    )
    routes = []
    for f in data.get("features", []):
        s = f["properties"]["summary"]
        coords = [(c[0], c[1]) for c in f["geometry"]["coordinates"]]
        routes.append(Route(coords, s["distance"] / METERS_PER_MILE, s["duration"] / 60))
    return routes


def _cells(route: Route) -> set:
    return {(round(lon, 2), round(lat, 2)) for lon, lat in route.coords}  # ~1 km grid


def _same_route(a: Route, b: Route) -> bool:
    ca, cb = _cells(a), _cells(b)
    return len(ca & cb) / min(len(ca), len(cb)) > SAME_ROUTE_OVERLAP


def _add_distinct(kept: list, candidates: list) -> None:
    for r in candidates:
        if len(kept) < MAX_ROUTES and len(r.coords) >= 2 and not any(_same_route(r, k) for k in kept):
            kept.append(r)


def _try(origin, dest, extra):
    """(routes, error). A rejected request is just 'no routes'; other errors are returned."""
    try:
        return _call(origin, dest, extra), None
    except ProviderRejected:
        return [], None
    except AnalysisError as exc:
        return [], exc


def get_routes(origin: Place, dest: Place) -> list:
    routes: list = []
    native, err = _try(origin, dest, {"alternative_routes": {"target_count": MAX_ROUTES, "share_factor": 0.6, "weight_factor": 1.6}})
    if err:
        raise err
    _add_distinct(routes, native)
    if len(routes) < MAX_ROUTES:
        # The plain best route plus the constrained variants, requested concurrently.
        variants = [{}] + [{"options": {"avoid_features": a}} for a in FALLBACK_AVOID]
        with ThreadPoolExecutor(max_workers=len(variants)) as pool:
            results = list(pool.map(lambda extra: _try(origin, dest, extra), variants))
        if not routes and results[0][1]:
            raise results[0][1]  # the plain route is essential; its failure is the real error
        for found, _ in results:  # variants' failures just mean fewer alternatives
            _add_distinct(routes, found)
    if not routes:
        raise RoutesUnavailable("No drivable truck route was found between these locations.")
    return routes
