"""Day 3 — the crawler: sitemap -> filter -> MinIO raw zone, resumable.

Design notes (the "why" matters more than the code):

* **Idempotent by partition**: everything is written under ``dt=YYYY-MM-DD``,
  so re-running on the same day overwrites today's files instead of appending
  duplicates. Yesterday's data is never touched.
* **Resume at page granularity**: ``_state/dt=.../pages_done.json`` records
  finished pages. A crashed run picks up where it stopped instead of re-fetching
  hundreds of pages.
* **Fail soft**: one broken job page must not kill the whole run. Errors are
  counted and reported; the page is retried on the next run.
* **Audit the filter**: rejected *titles* are stored under ``_rejects/`` so the
  keyword rules can be tuned with evidence instead of guesses.

Usage:
    python -m ingestion.scrape --pages 20
    python -m ingestion.scrape --date 2026-11-26 --pages 2 --verbose
    python -m ingestion.scrape --pages 20 --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import requests
from tenacity import RetryError

from .config import Settings, get_settings
from .explore import fetch, job_id_from_url, parse_jobposting, sitemap_job_urls
from .filter import classify
from .log import get_logger
from .storage import (
    ObjectStore,
    html_key,
    jobs_key,
    meta_key,
    rejects_key,
    state_key,
)

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
log = get_logger(__name__)
MAX_CONSECUTIVE_SITEMAP_CONNECTION_FAILURES = 3


class RateLimitedSession(requests.Session):
    """Space all HTTP attempts, including sitemap calls and retries."""

    def __init__(self, delay: float) -> None:
        super().__init__()
        self.delay = max(1.0, delay)
        self.last_request: float | None = None

    def request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        if self.last_request is not None:
            remaining = self.delay - (time.monotonic() - self.last_request)
            if remaining > 0:
                time.sleep(remaining)
        self.last_request = time.monotonic()
        return super().request(method, url, **kwargs)


# --------------------------------------------------------------------------- #
# state
# --------------------------------------------------------------------------- #
def load_state(store: ObjectStore, dt: str) -> dict[str, Any]:
    state = store.get_json(state_key(dt)) or {}
    return {
        "dt": dt,
        "done_pages": list(state.get("done_pages", [])),
        "failed_pages": list(state.get("failed_pages", [])),
        "failed_urls": dict(state.get("failed_urls", {})),
        "updated_at": state.get("updated_at"),
    }


def save_state(store: ObjectStore, dt: str, state: dict[str, Any]) -> None:
    state["updated_at"] = datetime.now(VN_TZ).isoformat(timespec="seconds")
    store.put_json(state_key(dt), state)


# --------------------------------------------------------------------------- #
# crawl
# --------------------------------------------------------------------------- #
@dataclass
class PageResult:
    page: int
    ok: bool = False
    warnings: list[str] = field(default_factory=list)
    failed_urls: list[str] = field(default_factory=list)
    sitemap_connection_failed: bool = False
    jobs_seen: int = 0
    jobs_skipped: int = 0
    jobs_it: int = 0
    jobs_rejected: int = 0
    jobs_duplicate: int = 0


def crawl_page(
    page: int,
    dt: str,
    store: ObjectStore,
    session: requests.Session,
    settings: Settings,
    seen_ids: set[str],
    verbose: bool = False,
    retry_urls: list[str] | None = None,
) -> PageResult:
    """Crawl one sitemap page and persist its IT jobs + reject audit trail."""
    result = PageResult(page=page)
    try:
        urls = retry_urls if retry_urls is not None else sitemap_job_urls(page, session)
    except (requests.RequestException, RetryError, ValueError) as exc:
        underlying = exc.last_attempt.exception() if isinstance(exc, RetryError) else exc
        result.sitemap_connection_failed = isinstance(
            underlying, requests.ConnectionError | requests.Timeout
        )
        result.warnings.append(f"sitemap page {page} failed: {underlying}")
        return result

    if not urls:
        result.ok = True
        log.info("scrape.empty_sitemap", page=page)
        return result

    def existing_rows(key: str) -> dict[str, dict[str, Any]]:
        text = store.get_text(key) or ""
        return {
            row["source_id"]: row
            for row in (json.loads(line) for line in text.splitlines() if line.strip())
        }

    it_records = existing_rows(jobs_key(dt, page))
    rejects = existing_rows(rejects_key(dt, page))
    crawled_at = datetime.now(VN_TZ).isoformat(timespec="seconds")

    for url in urls:
        result.jobs_seen += 1

        # Cheap pre-filter: the slug carries the title. If it clearly is a
        # non-IT role (sales, accounting...), skip the network request entirely.
        slug = url.rsplit("/", 1)[-1]
        slug_title = re.sub(r"-\d+$", "", slug).replace("-", " ")
        _, slug_reason = classify(slug_title, [])
        if slug_reason.startswith("non_it:"):
            result.jobs_skipped += 1
            result.jobs_rejected += 1
            rejects[job_id_from_url(url) or slug] = {
                "source_id": job_id_from_url(url) or slug,
                "title": slug_title,
                "reason": f"{slug_reason}:slug",
            }
            continue

        try:
            html = fetch(url, session)
        except (requests.RequestException, RetryError) as exc:
            result.warnings.append(f"{url}: {exc}")
            result.failed_urls.append(url)
            continue

        job = parse_jobposting(html, url)
        if job is None:
            result.warnings.append(f"{url}: no JobPosting JSON-LD")
            result.failed_urls.append(url)
            continue

        if job["source_id"] in seen_ids:
            result.jobs_duplicate += 1
            continue
        seen_ids.add(job["source_id"])

        is_it, reason = classify(job["title"], job["skills"])
        if not is_it:
            result.jobs_rejected += 1
            rejects[job["source_id"]] = {
                "source_id": job["source_id"],
                "title": job["title"],
                "reason": reason,
            }
            continue

        result.jobs_it += 1
        job["is_it_job"] = True
        job["filter_reason"] = reason
        it_records[job["source_id"]] = {
            "source": job["source"],
            "source_id": job["source_id"],
            "dt": dt,
            "sitemap_page": page,
            "crawled_at": crawled_at,
            "is_it_job": True,
            "filter_reason": reason,
            "job": job,
        }
        store.put_html(html_key(dt, job["source_id"]), html)

        if verbose:
            log.info("scrape.job_kept", title=job["title"], source_id=job["source_id"])

    store.put_jsonl(jobs_key(dt, page), list(it_records.values()))
    if rejects:
        store.put_jsonl(rejects_key(dt, page), list(rejects.values()))

    result.ok = not result.failed_urls
    return result


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Crawl TopDev IT jobs into the raw zone")
    parser.add_argument("--date", default=datetime.now(VN_TZ).strftime("%Y-%m-%d"))
    parser.add_argument("--pages", type=int, default=None)
    parser.add_argument("--start-page", type=int, default=1)
    parser.add_argument("--delay", type=float, default=None)
    parser.add_argument("--recheck-completed", action="store_true", help="Revisit completed pages")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    settings = get_settings()
    if args.pages is not None:
        settings = settings.model_copy(update={"max_pages_per_run": args.pages})
    if args.delay is not None:
        settings = settings.model_copy(update={"request_delay_seconds": args.delay})

    dt = args.date
    total_pages = settings.max_pages_per_run
    if not 1 <= args.start_page <= total_pages:
        parser.error("--start-page must be between 1 and --pages")
    store = ObjectStore.from_settings(settings)
    state = load_state(store, dt)
    done = set(state["done_pages"])
    pages = [
        p
        for p in range(args.start_page, total_pages + 1)
        if args.recheck_completed or p not in done
    ]

    log.info(
        "scrape.start",
        dt=dt,
        pages=total_pages,
        already_done=sorted(done),
        to_crawl=len(pages),
    )
    if args.dry_run:
        for page in pages:
            log.info("scrape.dry_run_page", page=page, target=jobs_key(dt, page))
        log.info("scrape.dry_run", to_crawl=len(pages), wrote=0)
        return 0
    if not pages:
        log.info("scrape.nothing_to_do", dt=dt, pages=total_pages)
        return 0

    started = time.monotonic()
    seen_ids: set[str] = set()
    summary = {
        "dt": dt,
        "pages_ok": 0,
        "pages_failed": 0,
        "jobs_seen": 0,
        "jobs_skipped": 0,
        "jobs_it": 0,
        "jobs_rejected": 0,
        "jobs_duplicate": 0,
    }

    consecutive_sitemap_connection_failures = 0
    with RateLimitedSession(settings.request_delay_seconds) as session:
        for page in pages:
            pending = state["failed_urls"].get(str(page))
            result = crawl_page(
                page,
                dt,
                store,
                session,
                settings,
                seen_ids,
                args.verbose,
                retry_urls=pending if pending else None,
            )

            if result.ok:
                state["done_pages"] = sorted({*state["done_pages"], page})
                state["failed_pages"] = [p for p in state["failed_pages"] if p != page]
                state["failed_urls"].pop(str(page), None)
                summary["pages_ok"] += 1
            else:
                state["done_pages"] = [p for p in state["done_pages"] if p != page]
                state["failed_pages"] = sorted({*state["failed_pages"], page})
                if result.failed_urls:
                    state["failed_urls"][str(page)] = result.failed_urls
                summary["pages_failed"] += 1
            save_state(store, dt, state)  # persist after every page -> crash-safe

            summary["jobs_seen"] += result.jobs_seen
            summary["jobs_skipped"] += result.jobs_skipped
            summary["jobs_it"] += result.jobs_it
            summary["jobs_rejected"] += result.jobs_rejected
            summary["jobs_duplicate"] += result.jobs_duplicate

            log.info(
                "scrape.page",
                page=page,
                ok=result.ok,
                seen=result.jobs_seen,
                skipped=result.jobs_skipped,
                it=result.jobs_it,
                rejected=result.jobs_rejected,
                duplicate=result.jobs_duplicate,
            )
            for warning in result.warnings:
                log.warning("scrape.warning", page=page, detail=warning)

            if result.sitemap_connection_failed:
                consecutive_sitemap_connection_failures += 1
            else:
                consecutive_sitemap_connection_failures = 0
            if (
                consecutive_sitemap_connection_failures
                >= MAX_CONSECUTIVE_SITEMAP_CONNECTION_FAILURES
            ):
                summary["pages_unattempted"] = (
                    len(pages) - summary["pages_ok"] - summary["pages_failed"]
                )
                log.error(
                    "scrape.sitemap_connection_abort",
                    consecutive_failures=consecutive_sitemap_connection_failures,
                    pages_unattempted=summary["pages_unattempted"],
                )
                break

    summary["elapsed_seconds"] = round(time.monotonic() - started, 1)
    summary["finished_at"] = datetime.now(VN_TZ).isoformat(timespec="seconds")
    store.put_json(meta_key(dt), summary)

    log.info("scrape.done", **summary)
    return 0 if summary["pages_failed"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
