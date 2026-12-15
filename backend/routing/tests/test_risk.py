import pytest

from routing.services.risk import Risk, assess_checkpoint, classify_rain, classify_snow, classify_wind

L, M, H, S, N = Risk.LOW, Risk.MODERATE, Risk.HIGH, Risk.SEVERE, Risk.NO_TRAVEL


@pytest.mark.parametrize(
    "mph,load,expected",
    [
        (0, 0, L), (24.9, 50_000, L), (25, 0, M), (34.9, 20_000, M),
        (35, 0, H), (44.9, 40_000, H), (45, 20_000, S), (45, 30_000, S),
        (45, 30_001, N), (54.9, 30_001, N), (54.9, 30_000, S),
        (55, 0, N), (80, 1_000, N),
        (35, 40_000, H), (35, 40_001, S), (44.9, 40_001, S),
        (30, 80_000, M),  # override only applies in its wind band
    ],
)
def test_wind(mph, load, expected):
    assert classify_wind(mph, load)[0] == expected


def test_wind_override_flag():
    assert classify_wind(47, 35_000) == (N, True)
    assert classify_wind(40, 45_000) == (S, True)
    assert classify_wind(47, 20_000) == (S, False)
    assert classify_wind(56, 90_000) == (N, False)  # already No Travel by base rule


@pytest.mark.parametrize(
    "rate,expected",
    [(0, L), (0.0999, L), (0.10, M), (0.25, M), (0.2501, H), (0.50, H),
     (0.5001, S), (1.00, S), (1.0001, N), (5, N)],
)
def test_rain(rate, expected):
    assert classify_rain(rate) == expected


@pytest.mark.parametrize(
    "rate,expected",
    [(0, L), (0.4999, L), (0.5, M), (1.0, M), (1.0001, H), (2.0, H),
     (2.0001, S), (3.0, S), (3.0001, N)],
)
def test_snow(rate, expected):
    assert classify_snow(rate) == expected


def test_plan_example():
    r = assess_checkpoint(47, 0.12, 0, 35_000)
    assert (r.wind, r.rain, r.snow, r.overall) == (N, M, L, N)
    assert r.load_override_applied and r.primary_conditions == ("wind",)


def test_overall_is_max_and_ties_reported():
    r = assess_checkpoint(30, 0.3, 1.5, 10_000)  # M, H, H
    assert r.overall == H and r.primary_conditions == ("rain", "snow")
    assert not r.load_override_applied


def test_low_has_no_primary():
    assert assess_checkpoint(5, 0, 0, 10_000).primary_conditions == ()


def test_weaker_condition_cannot_lower_overall():
    assert assess_checkpoint(60, 0, 0, 0).overall == N
    assert assess_checkpoint(0, 0, 4, 0).overall == N


@pytest.mark.parametrize("args", [(-1, 0, 0, 0), (0, -0.1, 0, 0), (0, 0, -1, 0), (0, 0, 0, -1), (float("nan"), 0, 0, 0)])
def test_invalid_values_rejected(args):
    with pytest.raises(ValueError):
        assess_checkpoint(*args)
