"""Crawler tests: filtering, dedupe, reject audit trail and resume state."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest
from ingestion import scrape
from ingestion.config import Settings

FIXTURES = Path(__file__).parent.parent / "docs" / "samples"
IT_HTML = gzip.decompress((FIXTURES / "topdev_job_it.html.gz").read_bytes()).decode()
BANK_HTML = gzip.decompress((FIXTURES / "topdev_job_bank.html.gz").read_bytes()).decode()


class FakeStore:
    """In-memory stand-in for ObjectStore."""

    def __init__(self) -> None:
        self.objects: dict[str, object] = {}

    def put_jsonl(self, key: str, rows: list[dict]) -> None:
        self.objects[key] = list(rows)

    def put_json(self, key: str, payload: dict) -> None:
        self.objects[key] = payload

    def put_html(self, key: str, html: str) -> None:
        self.objects[key] = html

    def get_text(self, key: str):
        rows = self.objects.get(key)
        return "\n".join(json.dumps(row) for row in rows) if rows is not None else None

    def get_json(self, key: str):
        return self.objects.get(key)


@pytest.fixture()
def settings() -> Settings:
    return Settings(request_delay_seconds=0, max_pages_per_run=2)


def test_crawl_page_keeps_it_jobs_and_records_rejects(monkeypatch, settings):
    store = FakeStore()
    monkeypatch.setattr(scrape, "sitemap_job_urls", lambda page, session: ["u-it", "u-bank"])
    monkeypatch.setattr(
        scrape, "fetch", lambda url, session: IT_HTML if url == "u-it" else BANK_HTML
    )

    result = scrape.crawl_page(
        page=1, dt="2026-11-26", store=store, session=object(), settings=settings, seen_ids=set()
    )

    assert result.ok is True
    assert result.jobs_seen == 2
    assert result.jobs_it == 1
    assert result.jobs_rejected == 1

    jobs = store.objects["jobs/dt=2026-11-26/page=001.jsonl"]
    assert len(jobs) == 1
    assert jobs[0]["source_id"] == "2138855"
    assert jobs[0]["filter_reason"] == "match:sharepoint"
    assert jobs[0]["dt"] == "2026-11-26"
    assert jobs[0]["job"]["title"].startswith("Chuyên viên Ứng dụng")

    rejects = store.objects["_rejects/dt=2026-11-26/page=001.jsonl"]
    assert len(rejects) == 1
    assert rejects[0]["reason"] == "no_it_keyword"

    assert "html/dt=2026-11-26/2138855.html.gz" in store.objects


def test_duplicate_ids_are_skipped_across_pages(monkeypatch, settings):
    store = FakeStore()
    seen: set[str] = set()
    monkeypatch.setattr(scrape, "sitemap_job_urls", lambda page, session: ["u-it"])
    monkeypatch.setattr(scrape, "fetch", lambda url, session: IT_HTML)

    first = scrape.crawl_page(
        page=1, dt="2026-11-26", store=store, session=object(), settings=settings, seen_ids=seen
    )
    second = scrape.crawl_page(
        page=2, dt="2026-11-26", store=store, session=object(), settings=settings, seen_ids=seen
    )

    assert first.jobs_it == 1
    assert second.jobs_it == 0
    assert second.jobs_duplicate == 1


def test_sitemap_failure_marks_page_failed(monkeypatch, settings):
    import requests

    store = FakeStore()

    def boom(page, session):
        raise requests.RequestException("network down")

    monkeypatch.setattr(scrape, "sitemap_job_urls", boom)

    result = scrape.crawl_page(
        page=1, dt="2026-11-26", store=store, session=object(), settings=settings, seen_ids=set()
    )
    assert result.ok is False
    assert result.warnings and "failed" in result.warnings[0]


def test_sitemap_outage_stops_after_three_and_resumes(monkeypatch, settings):
    import requests

    store = FakeStore()
    calls = []
    monkeypatch.setattr(scrape, "get_settings", lambda: settings)
    monkeypatch.setattr(scrape.ObjectStore, "from_settings", lambda settings: store)
    monkeypatch.setattr(scrape, "RateLimitedSession", lambda delay: requests.Session())

    def unavailable(page, session):
        calls.append(page)
        raise requests.exceptions.SSLError("connection failed")

    monkeypatch.setattr(scrape, "sitemap_job_urls", unavailable)
    assert scrape.main(["--date", "2026-11-26", "--pages", "5"]) == 2
    assert calls == [1, 2, 3]
    state = scrape.load_state(store, "2026-11-26")
    assert state["failed_pages"] == [1, 2, 3]
    assert state["done_pages"] == []
    assert store.get_json(scrape.meta_key("2026-11-26"))["pages_unattempted"] == 2

    calls.clear()
    monkeypatch.setattr(scrape, "sitemap_job_urls", lambda page, session: calls.append(page) or [])
    assert scrape.main(["--date", "2026-11-26", "--pages", "5"]) == 0
    assert calls == [1, 2, 3, 4, 5]
    state = scrape.load_state(store, "2026-11-26")
    assert state["failed_pages"] == []
    assert state["done_pages"] == [1, 2, 3, 4, 5]


def test_valid_sitemap_resets_consecutive_connection_failures(monkeypatch, settings):
    import requests

    store = FakeStore()
    calls = []
    monkeypatch.setattr(scrape, "get_settings", lambda: settings)
    monkeypatch.setattr(scrape.ObjectStore, "from_settings", lambda settings: store)
    monkeypatch.setattr(scrape, "RateLimitedSession", lambda delay: requests.Session())

    def intermittent(page, session):
        calls.append(page)
        if page != 3:
            raise requests.ConnectionError("offline")
        return []

    monkeypatch.setattr(scrape, "sitemap_job_urls", intermittent)
    assert scrape.main(["--date", "2026-11-26", "--pages", "5"]) == 2
    assert calls == [1, 2, 3, 4, 5]
    assert scrape.load_state(store, "2026-11-26")["done_pages"] == [3]


def test_retry_error_unwraps_connection_failure(monkeypatch, settings):
    import requests
    from tenacity import Future, RetryError

    future = Future(3)
    future.set_exception(requests.exceptions.SSLError("connection failed"))

    def fail(page, session):
        raise RetryError(future)

    monkeypatch.setattr(scrape, "sitemap_job_urls", fail)
    result = scrape.crawl_page(1, "2026-11-26", FakeStore(), object(), settings, set())
    assert result.sitemap_connection_failed
    assert "connection failed" in result.warnings[0]


def test_state_roundtrip_and_resume(settings):
    store = FakeStore()
    state = scrape.load_state(store, "2026-11-26")
    assert state["done_pages"] == []

    state["done_pages"] = [1, 2]
    scrape.save_state(store, "2026-11-26", state)

    reloaded = scrape.load_state(store, "2026-11-26")
    assert reloaded["done_pages"] == [1, 2]
    assert reloaded["updated_at"] is not None


def test_slug_prefilter_skips_network_call(monkeypatch, settings):
    store = FakeStore()
    calls: list[str] = []

    monkeypatch.setattr(
        scrape,
        "sitemap_job_urls",
        lambda page, session: ["https://topdev.vn/detail-jobs/nhan-vien-kinh-doanh-123"],
    )
    monkeypatch.setattr(scrape, "fetch", lambda url, session: calls.append(url) or IT_HTML)

    result = scrape.crawl_page(
        page=1, dt="2026-11-26", store=store, session=object(), settings=settings, seen_ids=set()
    )

    assert calls == [], "non-IT slug must not trigger a job page request"
    assert result.jobs_skipped == 1
    assert result.jobs_it == 0


def test_failed_url_retry_preserves_existing_jobs(monkeypatch, settings):
    import requests

    store = FakeStore()
    monkeypatch.setattr(scrape, "sitemap_job_urls", lambda page, session: ["u-it", "u-fail"])

    def first_fetch(url, session):
        if url == "u-fail":
            raise requests.RequestException("temporary")
        return IT_HTML

    monkeypatch.setattr(scrape, "fetch", first_fetch)
    first = scrape.crawl_page(1, "2026-11-26", store, object(), settings, set())
    assert not first.ok
    assert first.failed_urls == ["u-fail"]
    assert len(store.objects["jobs/dt=2026-11-26/page=001.jsonl"]) == 1

    calls = []
    monkeypatch.setattr(scrape, "fetch", lambda url, session: calls.append(url) or BANK_HTML)
    second = scrape.crawl_page(
        1, "2026-11-26", store, object(), settings, set(), retry_urls=first.failed_urls
    )
    assert second.ok
    assert calls == ["u-fail"]
    assert len(store.objects["jobs/dt=2026-11-26/page=001.jsonl"]) == 1
    assert len(store.objects["_rejects/dt=2026-11-26/page=001.jsonl"]) == 1


def test_main_records_failed_urls_and_retries_only_those(monkeypatch, settings):
    import requests

    store = FakeStore()
    monkeypatch.setattr(scrape, "get_settings", lambda: settings)
    monkeypatch.setattr(scrape.ObjectStore, "from_settings", lambda settings: store)
    monkeypatch.setattr(scrape, "RateLimitedSession", lambda delay: requests.Session())
    monkeypatch.setattr(scrape, "sitemap_job_urls", lambda page, session: ["u-it", "u-fail"])
    calls = []

    def fetch(url, session):
        calls.append(url)
        if url == "u-fail" and calls.count("u-fail") == 1:
            raise requests.RequestException("temporary")
        return IT_HTML if url == "u-it" else BANK_HTML

    monkeypatch.setattr(scrape, "fetch", fetch)
    assert scrape.main(["--date", "2026-11-26", "--pages", "1"]) == 2
    state = scrape.load_state(store, "2026-11-26")
    assert state["done_pages"] == []
    assert state["failed_urls"] == {"1": ["u-fail"]}
    assert scrape.main(["--date", "2026-11-26", "--pages", "1"]) == 0
    state = scrape.load_state(store, "2026-11-26")
    assert state["done_pages"] == [1]
    assert state["failed_urls"] == {}
    assert calls == ["u-it", "u-fail", "u-fail"]
    assert len(store.objects["jobs/dt=2026-11-26/page=001.jsonl"]) == 1


def test_rechecking_done_page_removes_done_if_url_fails(monkeypatch, settings):
    import requests

    store = FakeStore()
    scrape.save_state(store, "2026-11-26", {"done_pages": [1], "failed_pages": []})
    monkeypatch.setattr(scrape, "get_settings", lambda: settings)
    monkeypatch.setattr(scrape.ObjectStore, "from_settings", lambda settings: store)
    monkeypatch.setattr(scrape, "RateLimitedSession", lambda delay: requests.Session())
    monkeypatch.setattr(scrape, "sitemap_job_urls", lambda page, session: ["u-fail"])

    def fail(url, session):
        raise requests.RequestException("temporary")

    monkeypatch.setattr(scrape, "fetch", fail)
    assert scrape.main(["--date", "2026-11-26", "--pages", "1", "--recheck-completed"]) == 2
    state = scrape.load_state(store, "2026-11-26")
    assert state["done_pages"] == []
    assert state["failed_urls"] == {"1": ["u-fail"]}


def test_start_page_limits_backfill_range(monkeypatch, settings):
    import requests

    store = FakeStore()
    monkeypatch.setattr(scrape, "get_settings", lambda: settings)
    monkeypatch.setattr(scrape.ObjectStore, "from_settings", lambda settings: store)
    monkeypatch.setattr(scrape, "RateLimitedSession", lambda delay: requests.Session())
    visited = []
    monkeypatch.setattr(
        scrape, "sitemap_job_urls", lambda page, session: visited.append(page) or ["u-it"]
    )
    monkeypatch.setattr(scrape, "fetch", lambda url, session: IT_HTML)
    assert scrape.main(["--date", "2026-12-02", "--start-page", "2", "--pages", "3"]) == 0
    assert visited == [2, 3]
    assert set(scrape.load_state(store, "2026-12-02")["done_pages"]) == {2, 3}


def test_empty_sitemap_succeeds_without_overwriting_existing_objects(monkeypatch, settings):
    store = FakeStore()
    key = "jobs/dt=2026-11-26/page=001.jsonl"
    store.objects[key] = [{"source_id": "existing"}]
    monkeypatch.setattr(scrape, "sitemap_job_urls", lambda page, session: [])
    result = scrape.crawl_page(1, "2026-11-26", store, object(), settings, set())
    assert result.ok
    assert store.objects[key] == [{"source_id": "existing"}]


def test_invalid_sitemap_is_failed(monkeypatch, settings):
    store = FakeStore()

    def invalid(page, session):
        raise ValueError("Invalid sitemap XML")

    monkeypatch.setattr(scrape, "sitemap_job_urls", invalid)
    result = scrape.crawl_page(1, "2026-11-26", store, object(), settings, set())
    assert not result.ok
    assert "failed" in result.warnings[0]
