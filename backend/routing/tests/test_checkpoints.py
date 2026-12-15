from datetime import datetime, timezone

import pytest

from routing.services.checkpoints import cumulative_miles, generate_checkpoints, haversine_miles

DEP = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
MILE_LAT = 1 / 69.0933  # degrees of latitude per mile (approx.)


def meridian(miles, vertices=5):
    """A straight north-going route of ~`miles` length."""
    return [(0.0, i * miles * MILE_LAT / (vertices - 1)) for i in range(vertices)]


def test_haversine_one_degree():
    assert haversine_miles((0, 0), (0, 1)) == pytest.approx(69.09, abs=0.05)


def test_includes_origin_and_destination():
    cps = generate_checkpoints(meridian(110), 25, DEP, 120)
    assert cps[0].distance_miles == 0 and cps[0].eta == DEP
    assert cps[-1].distance_miles == pytest.approx(cumulative_miles(meridian(110))[-1])


def test_spacing_and_count():
    cps = generate_checkpoints(meridian(110), 25, DEP, 120)
    ds = [c.distance_miles for c in cps]
    assert [round(d) for d in ds[:-1]] == [0, 25, 50, 75, 100]
    assert len(cps) == 6


def test_exact_multiple_has_no_duplicate_destination():
    cps = generate_checkpoints(meridian(100), 25, DEP, 60)
    ds = [c.distance_miles for c in cps]
    assert len(cps) == 5 and ds == sorted(set(ds))


def test_short_route_still_has_both_endpoints():
    cps = generate_checkpoints(meridian(8), 25, DEP, 10)
    assert len(cps) == 2
    assert cps[0].span_miles == pytest.approx(cps[1].span_miles) == pytest.approx(4, abs=0.05)


@pytest.mark.parametrize("interval", [10, 25, 50])
def test_spans_sum_to_route_length(interval):
    coords = meridian(137)
    total = cumulative_miles(coords)[-1]
    cps = generate_checkpoints(coords, interval, DEP, 200)
    assert sum(c.span_miles for c in cps) == pytest.approx(total)
    assert all(c.span_miles > 0 for c in cps)


def test_final_partial_span_is_small():
    cps = generate_checkpoints(meridian(105), 25, DEP, 100)  # 100 -> 105 leg is 5 mi
    assert cps[-1].span_miles == pytest.approx(2.5, abs=0.05)
    assert cps[-2].span_miles == pytest.approx(15, abs=0.05)


def test_etas_increase_and_end_at_duration():
    cps = generate_checkpoints(meridian(200), 25, DEP, 180)
    etas = [c.eta for c in cps]
    assert etas == sorted(etas) and len(set(etas)) == len(etas)
    assert (etas[-1] - DEP).total_seconds() == pytest.approx(180 * 60)


def test_points_stay_on_route_and_follow_geometry():
    # L-shaped route: north then east. A straight origin->destination line would cut the corner.
    coords = [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
    cps = generate_checkpoints(coords, 25, DEP, 100)
    for c in cps:
        assert c.lon == pytest.approx(0) or c.lat == pytest.approx(1, abs=1e-6)
    assert any(c.lon == pytest.approx(0) and 0 < c.lat < 1 for c in cps)


@pytest.mark.parametrize(
    "coords,interval,dur",
    [([(0, 0)], 25, 10), ([(0, 0), (0, 0)], 25, 10), ([(0, 0), (0, 1)], 0, 10), ([(0, 0), (0, 1)], 25, -1)],
)
def test_invalid_input(coords, interval, dur):
    with pytest.raises(ValueError):
        generate_checkpoints(coords, interval, DEP, dur)
