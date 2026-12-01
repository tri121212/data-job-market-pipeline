"""Create the raw bucket in the local S3-compatible object store (idempotent).

Usage:
    python -m ingestion.ensure_bucket
"""

from __future__ import annotations

import os

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError
from dotenv import load_dotenv

from .log import get_logger

load_dotenv()
log = get_logger(__name__)


def ensure_bucket(bucket: str | None = None) -> str:
    endpoint = os.getenv("S3_ENDPOINT", "http://localhost:9000")
    bucket = bucket or os.getenv("S3_BUCKET", "raw")

    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "minioadmin"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin"),
        region_name=os.getenv("AWS_REGION", "us-east-1"),
    )

    try:
        s3.create_bucket(Bucket=bucket)
        log.info("bucket.ready", bucket=bucket, endpoint=endpoint, created=True)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in {"BucketAlreadyOwnedByYou", "BucketAlreadyExists"}:
            log.info("bucket.ready", bucket=bucket, endpoint=endpoint, created=False)
        else:
            raise
    return bucket


def main() -> int:
    try:
        ensure_bucket()
    except EndpointConnectionError:
        log.error(
            "bucket.unreachable",
            endpoint=os.getenv("S3_ENDPOINT", "http://localhost:9000"),
            hint="is the stack running? try: make up",
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
