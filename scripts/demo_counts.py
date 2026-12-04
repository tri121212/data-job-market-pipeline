"""Validate and report the isolated demo's warehouse totals."""

import psycopg
from ingestion.config import get_settings


def main():
    with psycopg.connect(get_settings().dsn) as connection, connection.cursor() as cursor:
        for name, query, expected in [
            ("raw_postings", "select count(*) from raw.job_postings", 3),
            ("fact_postings", "select count(*) from analytics_marts.fct_job_postings", 3),
            ("fact_job_skills", "select count(*) from analytics_marts.fct_job_skills", 6),
        ]:
            cursor.execute(query)
            actual = cursor.fetchone()[0]
            print(f"demo.{name}={actual} expected={expected}", flush=True)
            if actual != expected:
                raise SystemExit(f"demo validation failed: {name}")


if __name__ == "__main__":
    main()
