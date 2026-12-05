"""Persist deduplicated events and their minute aggregates transactionally."""

from contextlib import closing
from decimal import Decimal

import psycopg2

DDL = """
CREATE TABLE IF NOT EXISTS stream_events (
    symbol text NOT NULL,
    trade_id bigint NOT NULL,
    trade_time_ms bigint NOT NULL,
    price numeric(28,8) NOT NULL CHECK (price > 0),
    quantity numeric(28,8) NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (symbol, trade_id)
);
CREATE INDEX IF NOT EXISTS stream_events_window_idx ON stream_events (symbol, trade_time_ms);
CREATE TABLE IF NOT EXISTS stream_candles (
    symbol text NOT NULL,
    window_ms bigint NOT NULL,
    open numeric(28,8) NOT NULL,
    high numeric(28,8) NOT NULL,
    low numeric(28,8) NOT NULL,
    close numeric(28,8) NOT NULL,
    volume numeric(38,8) NOT NULL,
    trades bigint NOT NULL,
    PRIMARY KEY (symbol, window_ms)
);
"""


def initialize(dsn):
    with closing(psycopg2.connect(dsn)) as conn, conn, conn.cursor() as cur:
        cur.execute(DDL)


def write_events(dsn, rows):
    affected = set()
    inserted = 0
    with closing(psycopg2.connect(dsn)) as conn, conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", (1732597347,))
        for symbol, trade_id, timestamp_ms, price, quantity in rows:
            price, quantity = Decimal(price), Decimal(quantity)
            cur.execute(
                """INSERT INTO stream_events(symbol,trade_id,trade_time_ms,price,quantity)
                   VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING trade_id""",
                (symbol, trade_id, timestamp_ms, price, quantity),
            )
            if cur.fetchone():
                inserted += 1
                affected.add((symbol, timestamp_ms // 60000 * 60000))
            else:
                cur.execute(
                    "SELECT trade_time_ms,price,quantity FROM stream_events WHERE symbol=%s AND trade_id=%s",
                    (symbol, trade_id),
                )
                if cur.fetchone() != (timestamp_ms, price, quantity):
                    raise ValueError(f"conflicting_event symbol={symbol} trade_id={trade_id}")
        for symbol, start in sorted(affected):
            cur.execute(
                """INSERT INTO stream_candles(symbol,window_ms,open,high,low,close,volume,trades)
                   SELECT %s,%s,
                     (array_agg(price ORDER BY trade_time_ms,trade_id))[1],
                     max(price), min(price),
                     (array_agg(price ORDER BY trade_time_ms DESC,trade_id DESC))[1],
                     sum(quantity), count(*)
                   FROM stream_events WHERE symbol=%s AND trade_time_ms >= %s AND trade_time_ms < %s
                   ON CONFLICT (symbol,window_ms) DO UPDATE SET
                     open=EXCLUDED.open,high=EXCLUDED.high,low=EXCLUDED.low,
                     close=EXCLUDED.close,volume=EXCLUDED.volume,trades=EXCLUDED.trades""",
                (symbol, start, symbol, start, start + 60000),
            )
    return inserted, len(affected)
