"""Pure risk engine: no Django, HTTP or provider knowledge.

Inputs are already normalised: wind in mph, rain/snow in inches per hour,
load in pounds. Thresholds follow docs/PLAN.md section 5.
"""
from dataclasses import dataclass
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# Boundaries: wind steps are lower-inclusive (25 mph is Moderate); rain/snow steps
# are upper-inclusive after the first (0.25 in/hr is Moderate, above it High).


def _wind_base(mph: float) -> Risk:
    if mph < 25:
        return Risk.LOW
    if mph < 35:
        return Risk.MODERATE
    if mph < 45:
        return Risk.HIGH
    if mph < 55:
        return Risk.SEVERE
    return Risk.NO_TRAVEL


def classify_rain(in_per_hr: float) -> Risk:
    _check(in_per_hr)
    if in_per_hr < 0.10:
        return Risk.LOW
    if in_per_hr <= 0.25:
        return Risk.MODERATE
    if in_per_hr <= 0.50:
        return Risk.HIGH
    if in_per_hr <= 1.00:
        return Risk.SEVERE
    return Risk.NO_TRAVEL


def classify_snow(in_per_hr: float) -> Risk:
    _check(in_per_hr)
    if in_per_hr < 0.5:
        return Risk.LOW
    if in_per_hr <= 1.0:
        return Risk.MODERATE
    if in_per_hr <= 2.0:
        return Risk.HIGH
    if in_per_hr <= 3.0:
        return Risk.SEVERE
    return Risk.NO_TRAVEL


def classify_wind(mph: float, load_lb: float) -> tuple[Risk, bool]:
    """Return (risk, load_override_applied). Overrides only ever raise the risk."""
    _check(mph)
    _check(load_lb)
    base = _wind_base(mph)
    risk = base
    if 45 <= mph < 55 and load_lb > 30_000:
        risk = max(risk, Risk.NO_TRAVEL)
    elif 35 <= mph < 45 and load_lb > 40_000:
        risk = max(risk, Risk.SEVERE)
    return risk, risk > base


@dataclass(frozen=True)
class CheckpointRisk:
    wind: Risk
    rain: Risk
    snow: Risk
    load_override_applied: bool
    overall: Risk
    # Every condition tied for the worst risk; empty when overall is LOW.
    primary_conditions: tuple[str, ...]


def assess_checkpoint(wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_lb: float) -> CheckpointRisk:
    wind, overridden = classify_wind(wind_mph, load_lb)
    levels = {"wind": wind, "rain": classify_rain(rain_in_hr), "snow": classify_snow(snow_in_hr)}
    overall = max(levels.values())
    primary = tuple(k for k, v in levels.items() if v == overall) if overall > Risk.LOW else ()
    return CheckpointRisk(wind, levels["rain"], levels["snow"], overridden, overall, primary)


def _check(value: float) -> None:
    if value < 0 or value != value:
        raise ValueError(f"Invalid weather/load value: {value}")
