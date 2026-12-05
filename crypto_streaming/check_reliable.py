"""Check duplicates, out-of-order events and rollback on an isolated database."""

import os
import uuid
from contextlib import closing
from decimal import Decimal
from urllib.parse import quote

import psycopg2
from reliable_sink import initialize, write_events


def main():
    dsn = os.getenv("STREAM_TEST_DSN") or (
        "postgresql://stream:"
        + quote(os.environ["STREAM_DB_PASSWORD"], safe="")
        + "@127.0.0.1:15434/stream"
    )
    symbol = "TEST_" + uuid.uuid4().hex
    start = 1796449200000
    events = [
        (symbol, 1, start + 10000, "100", "2"),
        (symbol, 2, start + 20000, "110", "1"),
    ]
    initialize(dsn)
    assert write_events(dsn, events) == (2, 1)
    assert write_events(dsn, events) == (0, 0)
    assert write_events(dsn, [(symbol, 3, start + 6 * 60000, "120", "1")]) == (1, 1)
    assert write_events(dsn, [(symbol, 4, start + 30000, "90", "3")]) == (1, 1)
    try:
        write_events(
            dsn, [(symbol, 5, start + 40000, "101", "1"), (symbol, 1, start + 10000, "999", "2")]
        )
    except ValueError:
        pass
    else:
        raise AssertionError("conflicting event must fail")
    with closing(psycopg2.connect(dsn)) as conn, conn, conn.cursor() as cur:
        cur.execute(
            "SELECT open,high,low,close,volume,trades FROM stream_candles WHERE symbol=%s AND window_ms=%s",
            (symbol, start),
        )
        row = cur.fetchone()
        assert row == (Decimal(100), Decimal(110), Decimal(90), Decimal(90), Decimal(6), 3), row
        cur.execute("SELECT count(*) FROM stream_events WHERE symbol=%s AND trade_id=5", (symbol,))
        assert cur.fetchone()[0] == 0
        cur.execute("SELECT count(*) FROM stream_candles WHERE symbol=%s", (symbol,))
        assert cur.fetchone()[0] == 2
    print("late_event=PASS duplicate_replay=PASS conflicting_event_rollback=PASS candles=2")
    print("first_window open=100 high=110 low=90 close=90 volume=6 trades=3")


if __name__ == "__main__":
    main()
