"""Verify the dashboard limits and parameterizes read-only queries."""

from contextlib import nullcontext

import pytest
from crypto_streaming import dashboard_data


def test_requires_database_configuration(monkeypatch):
    monkeypatch.delenv("STREAM_DASHBOARD_DSN", raising=False)
    with pytest.raises(ValueError, match="DSN"):
        dashboard_data.load_candles()


def test_rejects_unbounded_requests(monkeypatch):
    monkeypatch.setenv("STREAM_DASHBOARD_DSN", "fixture")
    with pytest.raises(ValueError, match="limit"):
        dashboard_data.load_candles(limit=1001)


def test_queries_use_read_only_transaction_and_parameters(monkeypatch):
    queries = []

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, query, params=None):
            queries.append((query, params))

        def fetchall(self):
            return [{"symbol": "TEST"}]

    class Connection:
        def transaction(self):
            return nullcontext()

        def cursor(self):
            return Cursor()

        def close(self):
            pass

    monkeypatch.setenv("STREAM_DASHBOARD_DSN", "fixture")
    monkeypatch.setattr(dashboard_data.psycopg, "connect", lambda *args, **kwargs: Connection())
    symbols, selected, rows = dashboard_data.load_candles("TEST", 42)
    assert symbols == ["TEST"] and selected == "TEST" and rows == [{"symbol": "TEST"}]
    assert queries[0][0] == "SET TRANSACTION READ ONLY"
    assert queries[-1][1] == ("TEST", 42)
