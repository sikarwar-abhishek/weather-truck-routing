from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from .helpers import make_route

client = APIClient()


def payload(**over):
    data = {
        "origin": "Denver, CO",
        "destination": "Kansas City, MO",
        "departure_time": (timezone.now() + timedelta(hours=3)).isoformat(),
        "load_weight_lb": 38000,
        "checkpoint_interval_miles": 25,
    }
    return {**data, **over}


def test_health():
    r = client.get("/api/health/")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def post(**over):
    return client.post("/api/route-analyses/", payload(**over), format="json")


@pytest.mark.parametrize(
    "field,value",
    [
        ("origin", ""),
        ("destination", ""),
        ("load_weight_lb", 0),
        ("load_weight_lb", -5),
        ("checkpoint_interval_miles", 30),
        ("departure_time", (timezone.now() - timedelta(days=1)).isoformat()),
        ("departure_time", (timezone.now() + timedelta(days=30)).isoformat()),
        ("destination", "denver, co "),
    ],
)
def test_invalid_input(field, value):
    r = client.post("/api/route-analyses/", payload(**{field: value}), format="json")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_INPUT"


def test_interval_defaults_to_25(pipeline):
    data = payload()
    del data["checkpoint_interval_miles"]
    r = client.post("/api/route-analyses/", data, format="json")
    assert r.status_code == 200 and r.json()["request"]["checkpoint_interval_miles"] == 25


def test_missing_api_key_is_a_clear_error(settings):
    settings.ROUTING_API_KEY = ""
    r = post()
    assert r.status_code == 502 and r.json()["error"]["code"] == "UPSTREAM_SERVICE_ERROR"
    assert "not configured" in r.json()["error"]["message"]


# ---- full pipeline with mocked providers ----

def test_three_routes_ranked_by_risk(pipeline):
    body = post().json()
    assert [r["id"] for r in body["routes"]] == ["route-1", "route-2", "route-3"]
    assert body["recommended_route_id"] == "route-3"
    assert body["fastest_route_id"] == "route-1" and body["warnings"] == []
    s = {r["id"]: r["summary"] for r in body["routes"]}
    assert s["route-1"]["no_travel_miles"] > 0 and s["route-1"]["maximum_risk"] == "NO_TRAVEL"
    assert s["route-2"]["high_miles"] > 0 and s["route-2"]["no_travel_miles"] == 0
    assert s["route-3"]["maximum_risk"] == "LOW"
    assert "fewer" in body["recommendation_reason"] or "Recommended" in body["recommendation_reason"]
    assert body["routes"][2]["duration_delta_minutes"] == 10


def test_checkpoint_payload(pipeline):
    r1 = post().json()["routes"][0]
    first, last = r1["checkpoints"][0], r1["checkpoints"][-1]
    assert first["distance_miles"] == 0 and last["distance_miles"] > 100
    assert sum(c["span_miles"] for c in r1["checkpoints"]) == pytest.approx(
        r1["summary"]["low_miles"] + r1["summary"]["moderate_miles"] + r1["summary"]["high_miles"]
        + r1["summary"]["severe_miles"] + r1["summary"]["no_travel_miles"], abs=0.5)
    w = first["weather"]
    assert w["wind"]["value"] == 50.0 and w["wind"]["risk"] == "NO_TRAVEL"  # 38,000 lb at 50 mph
    assert first["overall_risk"] == "NO_TRAVEL" and first["primary_conditions"] == ["wind"]
    assert abs(w["forecast_offset_minutes"]) <= 30
    etas = [c["eta"] for c in r1["checkpoints"]]
    assert etas == sorted(etas)


def test_load_changes_wind_risk(pipeline):
    light = post(load_weight_lb=20000).json()["routes"][0]["summary"]
    heavy = post(load_weight_lb=38000).json()["routes"][0]["summary"]
    assert light["no_travel_miles"] == 0 and heavy["no_travel_miles"] > 0  # 50 mph: Severe vs No Travel


def test_fewer_than_three_routes_warns_without_padding(pipeline):
    pipeline["routes"] = pipeline["routes"][:2]
    body = post().json()
    assert len(body["routes"]) == 2
    assert [w["code"] for w in body["warnings"]] == ["FEWER_ROUTES"]


def test_geocoding_failure(pipeline):
    from routing.services.errors import GeocodingFailed
    pipeline["geocode_error"] = GeocodingFailed("Could not find a US location matching 'x'.")
    r = post()
    assert r.status_code == 422 and r.json()["error"]["code"] == "GEOCODING_FAILED"


def test_no_routes(pipeline, monkeypatch):
    from routing.services import analysis
    from routing.services.errors import RoutesUnavailable

    def none(o, d):
        raise RoutesUnavailable("none")

    monkeypatch.setattr(analysis, "get_routes", none)
    r = post()
    assert r.status_code == 404 and r.json()["error"]["code"] == "ROUTES_UNAVAILABLE"


def test_weather_timeout_is_upstream_error(pipeline):
    from routing.services.errors import UpstreamError
    pipeline["weather_error"] = UpstreamError("Open-Meteo is not responding.")
    r = post()
    assert r.status_code == 502 and r.json()["error"]["code"] == "UPSTREAM_SERVICE_ERROR"


def test_rate_limited(pipeline):
    from routing.services.errors import ProviderRateLimited
    pipeline["weather_error"] = ProviderRateLimited("limit")
    r = post()
    assert r.status_code == 429 and r.json()["error"]["code"] == "PROVIDER_RATE_LIMITED"


def test_partial_weather_failure_blocks_confident_recommendation(pipeline):
    pipeline["partial_fail_lons"] = {1.0}  # the otherwise-best route loses all weather
    body = post().json()
    assert body["recommended_route_id"] is None and "Route 3" in body["recommendation_reason"]
    assert [w["code"] for w in body["warnings"]] == ["WEATHER_PARTIALLY_UNAVAILABLE"]
    r3 = body["routes"][2]
    assert all(c["weather"] is None and c["overall_risk"] is None for c in r3["checkpoints"])
    assert r3["summary"]["unavailable_miles"] > 100


def test_forecast_out_of_range_marks_checkpoints_unavailable(pipeline):
    pipeline["routes"] = [make_route(0.0, 110, 60 * 24 * 5)]  # ETAs run past the mocked 70h forecast
    body = post().json()
    cps = body["routes"][0]["checkpoints"]
    assert cps[0]["weather"] is not None and cps[-1]["weather"] is None
    assert body["recommended_route_id"] is None  # too much of the route has no forecast


def test_same_place_rejected(pipeline, monkeypatch):
    import routing.services.analysis as a
    from routing.services.geocoding import Place
    monkeypatch.setattr(a, "geocode", lambda t: Place(t, 40.0, 0.0))
    r = post(destination="Denver CO downtown")
    assert r.status_code == 400 and r.json()["error"]["code"] == "INVALID_INPUT"


def test_heatmap_frames_for_slider(pipeline):
    hm = post().json()["heatmap"]
    n = len(hm["points"])
    assert hm["hours"] == 48 and len(hm["levels"]) == 49 and all(len(r) == n for r in hm["levels"])
    assert n == len({(round(p["lat"], 2), round(p["lon"], 2)) for p in hm["points"]})  # deduped
    # Mocked winds at 38,000 lb: lon 0.0 -> No Travel (4), 0.5 -> High (2), 1.0 -> Low (0).
    on_road = {p["lon"]: hm["levels"][0][i] for i, p in enumerate(hm["points"]) if p["lon"] in (0.0, 0.5, 1.0)}
    assert on_road == {0.0: 4, 0.5: 2, 1.0: 0}
    # Corridor: each checkpoint also has two sample points beside the road.
    assert n > 3 * len(post().json()["routes"][0]["checkpoints"])


def test_heatmap_with_no_weather_is_all_null(pipeline):
    pipeline["partial_fail_lons"] = {0.0, 0.5, 1.0}
    hm = post().json()["heatmap"]
    assert all(v is None for row in hm["levels"] for v in row)


def test_response_is_gzipped_when_accepted(pipeline):
    r = client.post("/api/route-analyses/", payload(), format="json", HTTP_ACCEPT_ENCODING="gzip")
    assert r.headers["Content-Encoding"] == "gzip"
