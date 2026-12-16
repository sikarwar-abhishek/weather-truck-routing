import pytest
from datetime import datetime, timedelta, timezone

from routing.services.checkpoints import generate_checkpoints, haversine_miles
from routing.services.heatmap import CORRIDOR_OFFSET_MILES, SIDE_EVERY, build_heatmap, corridor_points
from routing.services.weather import HourWeather, unique_points

DEP = datetime(2026, 12, 15, 8, 40, tzinfo=timezone.utc)
START = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)


def series(wind_by_hour, first=START, count=60):
    return {first + timedelta(hours=h): HourWeather(first + timedelta(hours=h), wind_by_hour(h), 0.0, 0.0)
            for h in range(count)}


def test_frames_start_at_departure_hour_and_cover_48_hours():
    hm = build_heatmap([(40.0, -100.0)], lambda a, b: series(lambda h: 5), DEP, 38000)
    assert hm["start_time"] == START.isoformat() and hm["hours"] == 48
    assert len(hm["levels"]) == 49 and all(len(r) == 1 for r in hm["levels"])
    assert hm["levels"][0] == [0]


def test_levels_follow_the_forecast_and_load_rules():
    wind = lambda h: 10 if h < 5 else 47  # 47 mph: Severe, but No Travel above 30,000 lb
    heavy = build_heatmap([(40.0, -100.0)], lambda a, b: series(wind), DEP, 38000)
    light = build_heatmap([(40.0, -100.0)], lambda a, b: series(wind), DEP, 20000)
    assert [heavy["levels"][h][0] for h in (0, 4, 5, 48)] == [0, 0, 4, 4]
    assert light["levels"][5] == [3]


def test_missing_forecast_is_null_per_point_and_hour():
    short = series(lambda h: 5, count=10)  # no data after +9h
    hm = build_heatmap([(1.0, 1.0), (2.0, 2.0)], lambda a, b: short if a == 1.0 else None, DEP, 1000)
    assert hm["levels"][0] == [0, None]
    assert hm["levels"][9] == [0, None] and hm["levels"][10] == [None, None]


def test_unique_points_dedupes_by_rounded_cell():
    pts = [(39.7412, -104.9901), (39.7449, -104.9873), (39.1, -94.58)]
    assert unique_points(pts) == [(39.7412, -104.9901), (39.1, -94.58)]


def test_corridor_points_sit_either_side_of_every_nth_checkpoint():
    coords = [(-100.0, 35.0), (-100.0, 36.0), (-100.0, 37.0)]  # due north
    cps = generate_checkpoints(coords, 10, DEP, 240)
    pts = corridor_points(coords, cps)
    sided = -(-len(cps) // SIDE_EVERY)
    assert len(cps) > SIDE_EVERY and len(pts) == len(cps) + 2 * sided
    i = 0
    for n, cp in enumerate(cps):
        assert pts[i] == (cp.lat, cp.lon)
        i += 1
        if n % SIDE_EVERY:
            continue
        (lat1, lon1), (lat2, lon2) = pts[i], pts[i + 1]
        i += 2
        for lat, lon in ((lat1, lon1), (lat2, lon2)):
            assert haversine_miles((cp.lon, cp.lat), (lon, lat)) == pytest.approx(CORRIDOR_OFFSET_MILES, rel=0.01)
            assert lat == pytest.approx(cp.lat, abs=1e-6)  # purely sideways for a north-going road
        assert lon1 > cp.lon > lon2 or lon2 > cp.lon > lon1
