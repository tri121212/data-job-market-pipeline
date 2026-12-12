"""Read minute aggregates for the local streaming dashboard."""

import os
from contextlib import closing

import psycopg
from psycopg.rows import dict_row


def load_candles(symbol=None, limit=240):
    dsn = os.environ.get("STREAM_DASHBOARD_DSN")
    if not dsn:
        raise ValueError("STREAM_DASHBOARD_DSN is required")
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    with (
        closing(psycopg.connect(dsn, connect_timeout=5, row_factory=dict_row)) as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute("SELECT DISTINCT symbol FROM stream_candles ORDER BY symbol LIMIT 100")
        symbols = [row["symbol"] for row in cur.fetchall()]
        selected = symbol if symbol in symbols else (symbols[0] if symbols else None)
        if not selected:
            return symbols, None, []
        cur.execute(
            """SELECT * FROM (SELECT symbol, window_ms, open, high, low, close, volume, trades
                   FROM stream_candles WHERE symbol = %s ORDER BY window_ms DESC LIMIT %s) latest
                   ORDER BY window_ms""",
            (selected, limit),
        )
        return symbols, selected, cur.fetchall()
