from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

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


def test_valid_request_reaches_stub():
    assert client.post("/api/route-analyses/", payload(), format="json").status_code == 501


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


def test_interval_defaults_to_25():
    data = payload()
    del data["checkpoint_interval_miles"]
    assert client.post("/api/route-analyses/", data, format="json").status_code == 501
