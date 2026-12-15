"""Orchestrates one route analysis: geocode, route, checkpoint, weather, risk, rank."""
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from .checkpoints import generate_checkpoints, haversine_miles
from .errors import InvalidInput
from .geocoding import geocode
from .heatmap import build_heatmap, corridor_points
from .recommendation import RouteCandidate, recommend, summarize
from .risk import Risk, assess_checkpoint
from .routing import MAX_ROUTES, get_routes
from .weather import fetch_forecasts, lookup, unique_points, weather_at

MIN_SEPARATION_MILES = 1.0


def _place(p):
    return {"name": p.name, "lat": p.lat, "lon": p.lon}


def _condition(value, unit, risk, **extra):
    return {"value": value, "unit": unit, "risk": risk.name, **extra}


def _checkpoint_json(cp, weather, assessment, load_lb):
    out = {
        "distance_miles": round(cp.distance_miles, 2), "lat": cp.lat, "lon": cp.lon,
        "span_miles": round(cp.span_miles, 2), "eta": cp.eta.isoformat(),
        "weather": None, "overall_risk": None, "primary_conditions": [],
    }
    if assessment:
        out["weather"] = {
            "forecast_time": weather.time.isoformat(),
            "forecast_offset_minutes": round((weather.time - cp.eta).total_seconds() / 60),
            "wind": _condition(weather.wind_mph, "mph", assessment.wind,
                               load_override_applied=assessment.load_override_applied),
            "rain": _condition(weather.rain_in_hr, "in/hr", assessment.rain),
            "snow": _condition(weather.snow_in_hr, "in/hr", assessment.snow),
        }
        out["overall_risk"] = assessment.overall.name
        out["primary_conditions"] = list(assessment.primary_conditions)
    return out


def analyze(data: dict) -> dict:
    departure, interval, load = data["departure_time"], data["checkpoint_interval_miles"], data["load_weight_lb"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        origin, dest = pool.map(geocode, [data["origin"], data["destination"]])
    if haversine_miles((origin.lon, origin.lat), (dest.lon, dest.lat)) < MIN_SEPARATION_MILES:
        raise InvalidInput("Origin and destination resolve to effectively the same place.")

    routes = get_routes(origin, dest)
    all_cps = [generate_checkpoints(r.coords, interval, departure, r.duration_minutes) for r in routes]
    corridor = [p for r, cps in zip(routes, all_cps) for p in corridor_points(r.coords, cps)]
    forecasts, _ = fetch_forecasts(corridor)  # includes every checkpoint, so one batched fetch serves both

    candidates, route_json = [], []
    for n, (route, cps) in enumerate(zip(routes, all_cps), start=1):
        rid = f"route-{n}"
        weathers = [weather_at(lookup(forecasts, c.lat, c.lon), c.eta) for c in cps]
        assessments = [
            assess_checkpoint(w.wind_mph, w.rain_in_hr, w.snow_in_hr, load) if w else None for w in weathers
        ]
        summary = summarize([(a.overall if a else None, c.span_miles) for a, c in zip(assessments, cps)])
        candidates.append(RouteCandidate(rid, f"Route {n}", route.duration_minutes, summary))
        route_json.append({
            "id": rid, "label": f"Route {n}",
            "geometry": {"type": "LineString", "coordinates": [list(c) for c in route.coords]},
            "distance_miles": round(route.distance_miles, 1),
            "duration_minutes": round(route.duration_minutes),
            "arrival_time": (departure + timedelta(minutes=route.duration_minutes)).isoformat(),
            "summary": {
                "low_miles": round(summary.miles[Risk.LOW], 1),
                "moderate_miles": round(summary.miles[Risk.MODERATE], 1),
                "high_miles": round(summary.high_miles, 1),
                "severe_miles": round(summary.severe_miles, 1),
                "no_travel_miles": round(summary.no_travel_miles, 1),
                "unavailable_miles": round(summary.unavailable_miles, 1),
                "average_risk": None if summary.average_risk is None else round(summary.average_risk, 2),
                "maximum_risk": summary.maximum_risk.name if summary.maximum_risk is not None else None,
                "checkpoint_counts": {r.name: summary.counts[r] for r in Risk},
                "unavailable_checkpoints": summary.unavailable_count,
            },
            "checkpoints": [_checkpoint_json(c, w, a, load) for c, w, a in zip(cps, weathers, assessments)],
        })

    fastest = min(candidates, key=lambda c: c.duration_minutes)
    for rj, c in zip(route_json, candidates):
        rj["duration_delta_minutes"] = round(c.duration_minutes - fastest.duration_minutes)
    rec = recommend(candidates)

    warnings = []
    if len(routes) < MAX_ROUTES:
        warnings.append({"code": "FEWER_ROUTES",
                         "message": f"Only {len(routes)} distinct route(s) were available; none were duplicated."})
    missing = sum(c.summary.unavailable_count for c in candidates)
    if missing:
        warnings.append({"code": "WEATHER_PARTIALLY_UNAVAILABLE",
                         "message": f"Weather is unavailable for {missing} checkpoint(s) (provider error or past the forecast range)."})
    return {
        "analysis_id": str(uuid.uuid4()),
        "request": {"origin": _place(origin), "destination": _place(dest),
                    "departure_time": departure.isoformat(), "load_weight_lb": load,
                    "checkpoint_interval_miles": interval},
        "recommended_route_id": rec.recommended_id,
        "recommendation_reason": rec.reason,
        "fastest_route_id": fastest.id,
        "routes": route_json,
        "heatmap": build_heatmap(
            unique_points(corridor),
            lambda lat, lon: lookup(forecasts, lat, lon), departure, load),
        "warnings": warnings,
    }
