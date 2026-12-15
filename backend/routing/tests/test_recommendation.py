import pytest

from routing.services.recommendation import RouteCandidate, rank_key, recommend, summarize
from routing.services.risk import Risk

L, M, H, S, N = Risk.LOW, Risk.MODERATE, Risk.HIGH, Risk.SEVERE, Risk.NO_TRAVEL


def route(id, duration, cps):
    return RouteCandidate(id, id.upper(), duration, summarize(cps))


def test_summarize_miles_counts_average():
    s = summarize([(L, 12.5), (M, 25), (H, 25), (S, 25), (N, 12.5)])
    assert s.miles[M] == 25 and s.no_travel_miles == 12.5 and s.counts[H] == 1
    assert s.total_miles == 100 and s.maximum_risk == N
    assert s.average_risk == pytest.approx((0 * 12.5 + 25 + 50 + 75 + 4 * 12.5) / 100)


def test_summarize_unavailable_excluded_from_average():
    s = summarize([(M, 50), (None, 50)])
    assert s.unavailable_miles == 50 and s.unavailable_count == 1
    assert s.average_risk == 1.0 and s.unavailable_fraction == 0.5


def test_summarize_all_unavailable():
    s = summarize([(None, 10)])
    assert s.average_risk is None and s.maximum_risk is None


def test_density_does_not_distort_average():
    coarse = summarize([(L, 50), (H, 50)])
    dense = summarize([(L, 25), (L, 25), (H, 25), (H, 25)])
    assert coarse.average_risk == dense.average_risk == 1.0


def test_slower_route_wins_with_fewer_severe():
    fast = route("a", 100, [(S, 40), (L, 60)])
    slow = route("b", 160, [(S, 10), (L, 90)])
    r = recommend([fast, slow])
    assert r.recommended_id == "b" and r.ranking == ["b", "a"]
    assert "30 fewer Severe miles than A" in r.reason and "adds 60 minutes" in r.reason


def test_high_miles_break_severe_tie():
    a = route("a", 100, [(S, 10), (H, 30), (L, 60)])
    b = route("b", 120, [(S, 10), (H, 10), (L, 80)])
    r = recommend([a, b])
    assert r.recommended_id == "b" and "fewer High miles" in r.reason


def test_average_risk_breaks_tie():
    a = route("a", 100, [(M, 50), (L, 50)])
    b = route("b", 100, [(M, 20), (L, 80)])
    r = recommend([a, b])
    assert r.recommended_id == "b" and "lower average risk" in r.reason


def test_duration_breaks_full_tie():
    a = route("a", 130, [(M, 100)])
    b = route("b", 120, [(M, 100)])
    r = recommend([a, b])
    assert r.recommended_id == "b" and "10 minutes shorter" in r.reason


def test_exact_tie_prefers_input_order_and_ignores_float_noise():
    a = route("a", 100, [(S, 25.0000001), (L, 75)])
    b = route("b", 100, [(S, 25.0), (L, 75)])
    assert recommend([a, b]).recommended_id == "a"
    assert rank_key(a) == rank_key(b)


def test_no_travel_outranks_severe():
    nt = route("a", 90, [(N, 5), (L, 95)])
    sv = route("b", 200, [(S, 80), (L, 20)])
    r = recommend([nt, sv])
    assert r.recommended_id == "b"  # a has No Travel miles, so b wins despite more Severe


def test_note_when_best_route_still_has_no_travel():
    a = route("a", 100, [(N, 20), (L, 80)])
    b = route("b", 100, [(N, 40), (L, 60)])
    r = recommend([a, b])
    assert r.recommended_id == "a" and "still has 20 No Travel miles" in r.reason


def test_missing_weather_blocks_recommendation():
    ok = route("a", 100, [(L, 100)])
    bad = route("b", 100, [(L, 60), (None, 40)])
    r = recommend([ok, bad])
    assert r.recommended_id is None and "B" in r.reason


def test_missing_weather_within_threshold_allowed():
    r = recommend([route("a", 100, [(L, 90), (None, 10)]), route("b", 100, [(M, 100)])])
    assert r.recommended_id == "a"


def test_single_route_and_empty():
    assert recommend([route("a", 100, [(L, 100)])]).recommended_id == "a"
    assert recommend([]).recommended_id is None


def test_tiny_average_risk_gap_does_not_beat_driving_time():
    # Live-test case: 0.00 vs 0.03 average risk must not justify a much slower route.
    safe_slow = route("a", 700, [(L, 100)])
    fast = route("b", 170, [(L, 97), (M, 3)])
    r = recommend([safe_slow, fast])
    assert r.recommended_id == "b"
    assert "within 0.05" in r.reason and "530 minutes shorter" in r.reason


def test_average_risk_gap_beyond_tolerance_still_wins():
    a = route("a", 100, [(M, 30), (L, 70)])  # average 0.30
    b = route("b", 500, [(M, 20), (L, 80)])  # average 0.20
    assert recommend([a, b]).recommended_id == "b"


def test_bands_are_a_total_order():
    r1, r2, r3 = (route(i, d, [(M, 100 * f), (L, 100 * (1 - f))]) for i, d, f in
                  [("a", 300, 0.00), ("b", 200, 0.04), ("c", 100, 0.06)])
    # a and b share a band (duration decides: b); c is in the next band (so it loses to both).
    assert recommend([r1, r2, r3]).ranking == ["b", "a", "c"]
