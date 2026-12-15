import pytest

from .helpers import make_route
from routing.services import routing
from routing.services.errors import ProviderRejected, RoutesUnavailable
from routing.services.geocoding import Place

A, B = Place("a", 40, 0), Place("b", 41.6, 0)


def patch_calls(monkeypatch, responses):
    """responses: list of list[Route] or Exception, consumed per _call."""
    seq, seen = list(responses), []

    def fake(origin, dest, extra):
        seen.append(extra)
        r = seq.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(routing, "_call", fake)
    return seen


def test_three_native_alternatives_need_one_call(monkeypatch):
    seen = patch_calls(monkeypatch, [[make_route(0), make_route(0.5), make_route(1.0)]])
    assert len(routing.get_routes(A, B)) == 3 and len(seen) == 1
    assert "alternative_routes" in seen[0]


def test_fallback_requests_fill_in_missing_routes(monkeypatch):
    seen = patch_calls(monkeypatch, [[make_route(0)], [make_route(0.5)], [make_route(1.0)]])
    assert len(routing.get_routes(A, B)) == 3
    assert seen[1]["options"]["avoid_features"] == ["tollways"]
    assert seen[2]["options"]["avoid_features"] == ["highways"]


def test_rejected_alternatives_still_include_the_plain_best_route(monkeypatch):
    # Mirrors the live API on a ~600 mi trip: alternatives -> 400, toll-free ~= plain route.
    seen = patch_calls(monkeypatch, [ProviderRejected("no alternatives"), [make_route(0)],
                                     [make_route(0)], [make_route(0.5)]])
    routes = routing.get_routes(A, B)
    assert len(routes) == 2 and routes[0].coords[0][0] == 0
    assert seen[1] == {}  # plain request right after the rejected alternatives


def test_duplicates_are_dropped_not_padded(monkeypatch):
    patch_calls(monkeypatch, [[make_route(0), make_route(0)], [make_route(0)], [make_route(0)]])
    assert len(routing.get_routes(A, B)) == 1


def test_never_more_than_three(monkeypatch):
    patch_calls(monkeypatch, [[make_route(i * 0.5) for i in range(5)]])
    assert len(routing.get_routes(A, B)) == 3


def test_no_routes_raises(monkeypatch):
    patch_calls(monkeypatch, [[], [], [], []])
    with pytest.raises(RoutesUnavailable):
        routing.get_routes(A, B)
