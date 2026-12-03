"""Protect the meaning of historical partitions."""

from datetime import datetime

import pytest
from ingestion import dag_partition


class FixedDatetime:
    @staticmethod
    def now(tz):
        return datetime(2026, 12, 3, tzinfo=tz)


def test_current_day_runs_crawler(monkeypatch):
    calls = []
    monkeypatch.setattr(dag_partition, "datetime", FixedDatetime)
    monkeypatch.setattr(dag_partition.scrape, "main", lambda argv: calls.append(argv) or 0)
    assert dag_partition.main(["--date", "2026-12-03", "--pages", "1"]) == 0
    assert calls == [["--date", "2026-12-03", "--pages", "1"]]


def test_historical_day_uses_only_existing_partition(monkeypatch):
    class Store:
        def list_keys(self, prefix):
            assert prefix == "jobs/dt=2026-12-01/"
            return [prefix + "page=001.jsonl"]

    monkeypatch.setattr(dag_partition, "datetime", FixedDatetime)
    monkeypatch.setattr(dag_partition.ObjectStore, "from_settings", lambda: Store())
    monkeypatch.setattr(dag_partition.scrape, "main", lambda _: pytest.fail("must not crawl"))
    assert dag_partition.main(["--date", "2026-12-01"]) == 0


def test_missing_historical_and_future_dates_fail(monkeypatch):
    class EmptyStore:
        def list_keys(self, prefix):
            return []

    monkeypatch.setattr(dag_partition, "datetime", FixedDatetime)
    monkeypatch.setattr(dag_partition.ObjectStore, "from_settings", lambda: EmptyStore())
    for day in ("2026-12-01", "2026-12-04"):
        with pytest.raises(SystemExit):
            dag_partition.main(["--date", day])
