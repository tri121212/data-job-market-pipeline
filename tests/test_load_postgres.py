"""Integration coverage for loader migrations and upserts on an isolated database."""

from __future__ import annotations

import os
import uuid
from datetime import date

import psycopg
import pytest
from ingestion.load import SCHEMA_SQL, ensure_schema, upsert_rows
from psycopg import sql


@pytest.fixture
def warehouse():
    dsn = os.getenv("TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("TEST_POSTGRES_DSN is required for PostgreSQL integration tests")
    name = "djm_test_" + uuid.uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with psycopg.connect(dsn, dbname=name) as conn:
                yield conn
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def test_migration_and_upsert_preserve_earliest_partition(warehouse):
    conn = warehouse
    legacy = SCHEMA_SQL.split("ALTER TABLE raw.job_postings ADD COLUMN")[0].replace(
        "    first_seen_dt date        NOT NULL,\n", ""
    )
    conn.execute(legacy)
    conn.execute(
        """INSERT INTO raw.job_postings
           (source_id, source, dt, payload, first_seen_at)
           VALUES ('legacy', 'topdev', '2026-12-01', '{}', '2026-11-26 12:00:00+07')"""
    )
    conn.commit()
    ensure_schema(conn)
    ensure_schema(conn)
    assert conn.execute("SELECT first_seen_dt FROM raw.job_postings").fetchone()[0] == date(
        2026, 11, 26
    )

    def row(day, title):
        return {"source_id": "new", "dt": day, "job": {"title": title}}

    assert upsert_rows(conn, [row("2026-12-01", "first")]) == (1, 0)
    assert upsert_rows(conn, [row("2026-12-01", "same")]) == (0, 1)
    assert upsert_rows(conn, [row("2026-12-02", "later")]) == (0, 1)
    assert upsert_rows(conn, [row("2026-11-30", "historical")]) == (0, 1)
    value = conn.execute(
        "SELECT count(*), min(first_seen_dt) FROM raw.job_postings WHERE source_id = 'new'"
    ).fetchone()
    assert value == (1, date(2026, 11, 30))


def test_seven_partition_replay_keeps_latest_data_and_is_idempotent(warehouse):
    import json
    from datetime import timedelta

    from ingestion.load import load_date

    class Store:
        def __init__(self):
            self.objects = {}
            for n in range(7):
                day = (date(2026, 11, 25) + timedelta(days=n)).isoformat()
                key = f"jobs/dt={day}/page=001.jsonl"
                self.objects[key] = json.dumps(
                    {"source_id": "shared", "dt": day, "job": {"title": day}}
                )

        def list_keys(self, prefix):
            return sorted(k for k in self.objects if k.startswith(prefix))

        def get_text(self, key):
            return self.objects[key]

    ensure_schema(warehouse)
    store = Store()
    days = [(date(2026, 11, 25) + timedelta(days=n)).isoformat() for n in range(7)]
    for day in reversed(days):
        assert load_date(store, warehouse, day)["files"] == 1
    for day in days:
        assert load_date(store, warehouse, day)["rows"] == 1
    row = warehouse.execute(
        "SELECT count(*), min(first_seen_dt), max(dt), max(title) FROM raw.job_postings"
    ).fetchone()
    assert row == (1, date(2026, 11, 25), date(2026, 12, 1), "2026-12-01")


def test_interrupted_transaction_can_be_retried_without_duplicate(warehouse):
    import subprocess
    import sys

    from psycopg.conninfo import make_conninfo

    ensure_schema(warehouse)
    worker = """
import os
import time
import psycopg
from ingestion.load import UPSERT_SQL, record_params
with psycopg.connect(os.environ["ISOLATED_TEST_DSN"]) as conn:
    conn.execute(UPSERT_SQL, record_params({"source_id": "retry-job", "dt": "2026-11-30", "job": {"title": "retry"}}))
    print("ready", flush=True)
    time.sleep(60)
"""
    env = os.environ.copy()
    env["ISOLATED_TEST_DSN"] = make_conninfo(
        os.environ["TEST_POSTGRES_DSN"], dbname=warehouse.info.dbname
    )
    process = subprocess.Popen(
        [sys.executable, "-c", worker], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env
    )
    try:
        assert process.stdout.readline().strip() == b"ready"
    finally:
        process.kill()
        process.communicate(timeout=10)
    assert warehouse.execute("SELECT count(*) FROM raw.job_postings").fetchone()[0] == 0
    row = {"source_id": "retry-job", "dt": "2026-11-30", "job": {"title": "retry"}}
    assert upsert_rows(warehouse, [row]) == (1, 0)
    assert upsert_rows(warehouse, [row]) == (0, 1)
    assert warehouse.execute("SELECT count(*) FROM raw.job_postings").fetchone()[0] == 1
