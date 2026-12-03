"""Run today's crawl or validate an existing historical partition."""

from __future__ import annotations

import argparse
from datetime import date, datetime
from zoneinfo import ZoneInfo

from . import scrape
from .storage import ObjectStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True, type=date.fromisoformat)
    parser.add_argument("--pages", type=int, default=1)
    args = parser.parse_args(argv)
    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    if args.date > today:
        parser.error("future partitions cannot be crawled or replayed")
    if args.date == today:
        return scrape.main(["--date", args.date.isoformat(), "--pages", str(args.pages)])
    prefix = f"jobs/dt={args.date.isoformat()}/"
    if not ObjectStore.from_settings().list_keys(prefix):
        parser.error("historical partition is missing; refusing to fabricate history")
    print(f"Replaying existing historical partition: {prefix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
