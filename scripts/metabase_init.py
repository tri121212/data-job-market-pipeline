"""Create local-only Metabase credentials and provision a read-only warehouse role."""

import os
import secrets
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg import sql

root = Path(__file__).resolve().parent.parent
path = root / ".env.metabase"
if not path.exists():
    password = secrets.token_hex(24)
    reader = secrets.token_hex(24)
    values = {
        "POSTGRES_PASSWORD": password,
        "MB_DB_PASS": password,
        "DJM_METABASE_READER_PASSWORD": reader,
    }
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        for key, value in values.items():
            output.write(f"{key}={value}\n")
    print("Created private Metabase credentials.")
else:
    print("Keeping existing Metabase credentials.")

local = dotenv_values(root / ".env")
secret = dotenv_values(path)
with (
    psycopg.connect(
        host="localhost",
        port=local.get("POSTGRES_PORT", "5433"),
        user=local.get("POSTGRES_USER", "djm"),
        password=local.get("POSTGRES_PASSWORD", "djm_dev_password"),
        dbname=local.get("POSTGRES_DB", "jobmarket"),
        autocommit=True,
    ) as conn,
    conn.cursor() as cur,
):
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", ("djm_metabase_reader",))
    if cur.fetchone() is None:
        cur.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier("djm_metabase_reader"),
                sql.Literal(secret["DJM_METABASE_READER_PASSWORD"]),
            )
        )
    cur.execute("GRANT USAGE ON SCHEMA analytics_marts TO djm_metabase_reader")
    cur.execute("GRANT SELECT ON ALL TABLES IN SCHEMA analytics_marts TO djm_metabase_reader")
    cur.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA analytics_marts "
        "GRANT SELECT ON TABLES TO djm_metabase_reader"
    )
print("Metabase warehouse reader is configured.")
