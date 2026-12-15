import pytest

from .helpers import make_route
from routing.services import routing
from routing.services.errors import ProviderRateLimited, ProviderRejected, RoutesUnavailable, UpstreamError
from routing.services.geocoding import Place

A, B = Place("a", 40, 0), Place("b", 41.6, 0)


def patch_calls(monkeypatch, **by_kind):
    """Answer _call by request kind: native / plain / tolls / highways (value: routes or Exception)."""
    seen = []

    def kind(extra):
        if "alternative_routes" in extra:
            return "native"
        return {"tollways": "tolls", "highways": "highways"}.get(
            (extra.get("options") or {}).get("avoid_features", [None])[0], "plain")

    def fake(origin, dest, extra):
        seen.append(kind(extra))
        r = by_kind.get(kind(extra), [])
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(routing, "_call", fake)
    return seen


def test_three_native_alternatives_need_one_call(monkeypatch):
    seen = patch_calls(monkeypatch, native=[make_route(0), make_route(0.5), make_route(1.0)])
    assert len(routing.get_routes(A, B)) == 3 and seen == ["native"]


def test_fallback_requests_fill_in_missing_routes(monkeypatch):
    patch_calls(monkeypatch, native=ProviderRejected("x"), plain=[make_route(0)],
                tolls=[make_route(0.5)], highways=[make_route(1.0)])
    routes = routing.get_routes(A, B)
    assert [r.coords[0][0] for r in routes] == [0, 0.5, 1.0]  # plain route first, then variants in order


def test_rejected_alternatives_still_include_the_plain_best_route(monkeypatch):
    # Mirrors the live API on a ~600 mi trip: alternatives -> 400, toll-free ~= plain route.
    patch_calls(monkeypatch, native=ProviderRejected("no alternatives"), plain=[make_route(0)],
                tolls=[make_route(0)], highways=[make_route(0.5)])
    routes = routing.get_routes(A, B)
    assert len(routes) == 2 and routes[0].coords[0][0] == 0


def test_duplicates_are_dropped_not_padded(monkeypatch):
    patch_calls(monkeypatch, native=[make_route(0), make_route(0)], plain=[make_route(0)], tolls=[make_route(0)])
    assert len(routing.get_routes(A, B)) == 1


def test_never_more_than_three(monkeypatch):
    patch_calls(monkeypatch, native=[make_route(i * 0.5) for i in range(5)])
    assert len(routing.get_routes(A, B)) == 3


def test_no_routes_raises(monkeypatch):
    patch_calls(monkeypatch)
    with pytest.raises(RoutesUnavailable):
        routing.get_routes(A, B)


def test_variant_failure_only_reduces_alternatives(monkeypatch):
    patch_calls(monkeypatch, native=ProviderRejected("x"), plain=[make_route(0)],
                tolls=UpstreamError("down"), highways=[make_route(1.0)])
    assert len(routing.get_routes(A, B)) == 2


def test_plain_route_failure_is_the_reported_error(monkeypatch):
    patch_calls(monkeypatch, native=ProviderRejected("x"), plain=ProviderRateLimited("slow"), tolls=[make_route(0.5)])
    with pytest.raises(ProviderRateLimited):
        routing.get_routes(A, B)


def test_variant_rate_limit_only_reduces_alternatives(monkeypatch):
    patch_calls(monkeypatch, native=ProviderRejected("x"), plain=[make_route(0)], tolls=ProviderRateLimited("slow"))
    assert len(routing.get_routes(A, B)) == 1
