"""Pure route aggregation and recommendation (no Django, HTTP or providers).

Routes are ranked lexicographically, never by a blended score:
(no_travel_miles, severe_miles, high_miles, average_risk, duration).
No Travel comes first because it is worse than Severe (docs/PLAN.md section 6).

Deliberate deviation: average risk is compared in bands of AVERAGE_RISK_STEP,
so a tiny average-risk gap (0.00 vs 0.03) cannot beat hours of driving time.
Within a band, duration decides. See README "Recommendation algorithm".
"""
from dataclasses import dataclass, field
from typing import Optional, Sequence

from .risk import Risk

# If more than this share of any route's miles has no weather data, a
# recommendation would be a guess, so none is made.
MAX_UNAVAILABLE_FRACTION = 0.20

# Average risks closer than this count as equal (banded, so ranking stays transitive).
AVERAGE_RISK_STEP = 0.05


@dataclass(frozen=True)
class RouteSummary:
    miles: dict  # Risk -> route miles in that class
    counts: dict  # Risk -> number of checkpoints
    unavailable_miles: float
    unavailable_count: int
    total_miles: float
    average_risk: Optional[float]  # None when no checkpoint has data
    maximum_risk: Optional[Risk]

    @property
    def no_travel_miles(self): return self.miles[Risk.NO_TRAVEL]
    @property
    def severe_miles(self): return self.miles[Risk.SEVERE]
    @property
    def high_miles(self): return self.miles[Risk.HIGH]
    @property
    def unavailable_fraction(self): return self.unavailable_miles / self.total_miles


def summarize(checkpoints: Sequence[tuple[Optional[Risk], float]]) -> RouteSummary:
    """Aggregate (risk, span_miles) pairs; risk None means weather unavailable.

    Average risk is distance-weighted over miles that have data, so checkpoint
    density cannot distort it.
    """
    miles = {r: 0.0 for r in Risk}
    counts = {r: 0 for r in Risk}
    unavailable_miles, unavailable_count = 0.0, 0
    for risk, span in checkpoints:
        if risk is None:
            unavailable_miles += span
            unavailable_count += 1
        else:
            miles[risk] += span
            counts[risk] += 1
    known = sum(miles.values())
    average = sum(int(r) * m for r, m in miles.items()) / known if known > 0 else None
    maximum = max((r for r in Risk if counts[r]), default=None)
    return RouteSummary(miles, counts, unavailable_miles, unavailable_count,
                        known + unavailable_miles, average, maximum)


@dataclass(frozen=True)
class RouteCandidate:
    id: str
    label: str
    duration_minutes: float
    summary: RouteSummary


@dataclass(frozen=True)
class Recommendation:
    recommended_id: Optional[str]
    reason: str
    ranking: list = field(default_factory=list)  # route ids, best first


def rank_key(route: RouteCandidate) -> tuple:
    s = route.summary
    # Rounded so float noise (25.0000001 vs 25) cannot break a true tie.
    avg = 0.0 if s.average_risk is None else s.average_risk
    return (round(s.no_travel_miles, 3), round(s.severe_miles, 3), round(s.high_miles, 3),
            int(avg / AVERAGE_RISK_STEP + 1e-9), round(route.duration_minutes, 3))


_CRITERIA = ["No Travel miles", "Severe miles", "High miles", "average risk", "duration"]


def recommend(routes: Sequence[RouteCandidate]) -> Recommendation:
    if not routes:
        return Recommendation(None, "No routes available.")
    unreliable = [r.label for r in routes if r.summary.unavailable_fraction > MAX_UNAVAILABLE_FRACTION]
    if unreliable:
        return Recommendation(
            None,
            f"Weather data is missing for too much of {', '.join(unreliable)} "
            f"(over {MAX_UNAVAILABLE_FRACTION:.0%} of the route) to recommend a route reliably.",
        )

    ordered = sorted(routes, key=rank_key)  # stable: input order breaks exact ties
    best = ordered[0]
    ranking = [r.id for r in ordered]
    parts = []
    if len(ordered) == 1:
        parts.append(f"Only one route was available ({best.summary.no_travel_miles:.0f} No Travel, "
                     f"{best.summary.severe_miles:.0f} Severe miles).")
    else:
        parts.append(_why(best, ordered[1]))
        fastest = min(routes, key=lambda r: r.duration_minutes)
        extra = best.duration_minutes - fastest.duration_minutes
        if extra > 0.5:
            parts.append(f"It adds {extra:.0f} minutes compared with the fastest route ({fastest.label}).")
    if best.summary.no_travel_miles > 0:
        parts.append(f"Note: this route still has {best.summary.no_travel_miles:.0f} No Travel miles.")
    return Recommendation(best.id, " ".join(parts), ranking)


def _why(best: RouteCandidate, other: RouteCandidate) -> str:
    kb, ko = rank_key(best), rank_key(other)
    i = next((n for n in range(5) if kb[n] != ko[n]), None)
    if i is None:
        return f"Recommended: equivalent to {other.label}; listed first."
    name = _CRITERIA[i]
    if i <= 2:
        return f"Recommended because it has {ko[i] - kb[i]:.0f} fewer {name} than {other.label} ({kb[i]:.0f} vs {ko[i]:.0f})."
    if i == 3:
        return (f"Recommended because it has lower average risk than {other.label} "
                f"({_avg(best):.2f} vs {_avg(other):.2f}) with the same High/Severe/No Travel miles.")
    minutes = ko[i] - kb[i]
    if _avg(best) != _avg(other):
        return (f"Recommended: same High/Severe/No Travel miles as {other.label} and average risk within "
                f"{AVERAGE_RISK_STEP} ({_avg(best):.2f} vs {_avg(other):.2f}), so it wins on time ({minutes:.0f} minutes shorter).")
    return f"Recommended: same risk profile as {other.label} but {minutes:.0f} minutes shorter."


def _avg(route: RouteCandidate) -> float:
    return route.summary.average_risk or 0.0
