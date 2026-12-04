"""Check the daily warehouse and compare successful daily load counts."""

import argparse
import json
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import psycopg
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent


def successful_load_rows(path):
    """Read the last completed run's load count from an append-only daily log."""
    if not path.exists():
        return None
    current = None
    completed = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("start: "):
            current = None
        elif line.startswith("{"):
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("event") == "load.done":
                current = event.get("rows")
        elif line.startswith("done: ") and isinstance(current, int):
            completed = current
            current = None
    return completed


def current_load_rows(path, run_id):
    """Read the current run's final load count, if present."""
    for line in reversed(path.read_text(encoding="utf-8").splitlines()):
        if line.startswith("{"):
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("run_id") == run_id and event.get("event") == "load.done":
                return event.get("rows")
    return None


def evaluate(count, latest, now, today_rows, previous_rows, maximum=1000000):
    """Return check failures with enough detail for an operational alert."""
    errors = []
    if not 1 <= count <= maximum:
        errors.append(f"Số dòng raw ngoài khoảng 1-{maximum}: {count}.")
    if latest is None:
        errors.append("Không có thời điểm cập nhật dữ liệu.")
    elif now - latest > timedelta(hours=24):
        errors.append(f"Dữ liệu quá 24 giờ: lần cập nhật gần nhất {latest.isoformat()}.")
    elif latest > now + timedelta(minutes=5):
        errors.append(f"Thời điểm cập nhật ở tương lai: {latest.isoformat()}.")
    if not isinstance(today_rows, int):
        errors.append("Không tìm thấy số dòng nạp của lượt chạy hiện tại.")
    elif previous_rows is not None and today_rows < previous_rows * 0.7:
        errors.append(f"Số dòng nạp giảm hơn 30%: hôm nay {today_rows}, hôm trước {previous_rows}.")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    local = dotenv_values(ROOT / ".env")
    dsn = os.environ.get("DJM_QUALITY_DSN")
    connection = (
        psycopg.connect(dsn, connect_timeout=10)
        if dsn
        else psycopg.connect(
            host=local.get("POSTGRES_HOST", "localhost"),
            port=local.get("POSTGRES_PORT", "5433"),
            user=local.get("POSTGRES_USER", "djm"),
            password=local.get("POSTGRES_PASSWORD"),
            dbname=local.get("POSTGRES_DB", "jobmarket"),
            connect_timeout=10,
        )
    )
    with connection, connection.cursor() as cursor:
        cursor.execute("select count(*), max(last_seen_at) from raw.job_postings")
        count, latest = cursor.fetchone()
    current = current_load_rows(args.log, args.run_id)
    previous_path = ROOT / "logs" / f"pipeline-{args.date - timedelta(days=1)}.log"
    previous = successful_load_rows(previous_path)
    maximum = int(os.environ.get("DJM_QUALITY_MAX_ROWS", "1000000"))
    errors = evaluate(count, latest, datetime.now(UTC), current, previous, maximum)
    print(
        f"quality.raw_rows={count} latest_seen={latest} load_rows={current} previous_rows={previous}"
    )
    if previous is None:
        print("quality.baseline_unavailable: previous daily load comparison skipped")
    for error in errors:
        print(f"quality.failure: {error}")
    if errors:
        raise SystemExit(1)
    print("quality.passed")


if __name__ == "__main__":
    main()
