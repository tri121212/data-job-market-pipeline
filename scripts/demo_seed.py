"""Write three synthetic job records to the demo-only MinIO bucket."""

import time
from datetime import UTC, datetime

import boto3
import psycopg
from botocore.exceptions import BotoCoreError, ClientError
from ingestion.config import get_settings
from ingestion.storage import ObjectStore, jobs_key


def main():
    settings = get_settings()
    client = boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        region_name=settings.aws_region,
    )
    for attempt in range(60):
        try:
            with psycopg.connect(settings.dsn, connect_timeout=2):
                pass
            client.list_buckets()
            break
        except (psycopg.OperationalError, BotoCoreError, ClientError):
            if attempt == 59:
                raise
            time.sleep(1)
    client.create_bucket(Bucket=settings.s3_bucket)
    jobs = [
        ("1001", "Senior Backend Engineer", "Acme", "Hà Nội", ["Python", "PostgreSQL"]),
        ("1002", "Junior Data Engineer", "Beta", "Hồ Chí Minh", ["Python", "SQL"]),
        ("1003", "Fresher Developer", "Gamma", "Hà Nội", ["Java", "SQL"]),
    ]
    rows = []
    for source_id, title, company, region, skills in jobs:
        rows.append(
            {
                "source_id": source_id,
                "source": "topdev",
                "dt": "2026-01-01",
                "is_it_job": True,
                "filter_reason": "demo",
                "crawled_at": datetime.now(UTC).isoformat(),
                "job": {
                    "title": title,
                    "company": company,
                    "company_id": source_id,
                    "url": f"https://example.com/jobs/{source_id}",
                    "location_region": region,
                    "skills": skills,
                    "posted_at": "2026-01-01",
                    "is_salary_negotiable": True,
                },
            }
        )
    ObjectStore(settings.s3_bucket, client).put_jsonl(jobs_key("2026-01-01", 1), rows)
    print("demo.seeded records=3", flush=True)


if __name__ == "__main__":
    main()
