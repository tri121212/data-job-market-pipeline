"""Tests for safe and repeatable dashboard provisioning."""

import pytest
from scripts import metabase_dashboard as dashboard


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, existing_dashboard=False, cards=None):
        self.calls = []
        self.existing_dashboard = existing_dashboard
        self.cards = cards or []

    def request(self, method, url, json=None, timeout=None):
        self.calls.append((method, url, json))
        path = url.removeprefix(dashboard.BASE_URL)
        if path == "/api/dashboard" and method == "GET":
            return FakeResponse(
                [{"name": dashboard.DASHBOARD_NAME, "id": 2}] if self.existing_dashboard else []
            )
        if path == "/api/database":
            return FakeResponse({"data": [{"name": dashboard.DATABASE_NAME, "id": 1}]})
        if path == "/api/card" and method == "GET":
            return FakeResponse(self.cards)
        if path == "/api/card" and method == "POST":
            return FakeResponse({"id": 10 + len(self.calls)})
        if path == "/api/dashboard" and method == "POST":
            return FakeResponse({"id": 2})
        return FakeResponse({})


def test_existing_dashboard_is_not_changed():
    session = FakeSession(existing_dashboard=True)
    dashboard.provision(session, {}, {})
    assert [call[0] for call in session.calls] == ["GET"]


def test_creates_three_cards_with_expected_axes():
    session = FakeSession()
    dashboard.provision(session, {}, {})
    cards = [
        data
        for method, url, data in session.calls
        if method == "POST" and url.endswith("/api/card")
    ]
    assert len(cards) == 3
    assert cards[0]["visualization_settings"]["graph.dimensions"] == ["ngay", "ky_nang"]
    assert cards[1]["visualization_settings"]["graph.metrics"] == ["luong_trung_vi_vnd"]
    layout = next(data for method, _, data in session.calls if method == "PUT")
    assert len(layout["dashcards"]) == 3


def test_existing_orphan_question_stops_before_creating_cards():
    session = FakeSession(cards=[{"name": dashboard.QUESTIONS[1][0]}])
    with pytest.raises(RuntimeError, match="exists without the dashboard"):
        dashboard.provision(session, {}, {})
    assert all(method != "POST" for method, _, _ in session.calls)
