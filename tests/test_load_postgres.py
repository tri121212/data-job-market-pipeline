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
