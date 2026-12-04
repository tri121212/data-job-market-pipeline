"""Run a small local ELT demonstration with disposable Docker services."""

import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / ".venv/bin/python"
DBT = ROOT / ".venv/bin/dbt"
POSTGRES_IMAGE = "postgres:16"
MINIO_IMAGE = "pgsty/minio:RELEASE.2026-08-04T00-00-00Z"


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def port(name, container_port):
    output = run("docker", "port", name, container_port, capture_output=True).stdout.strip()
    return int(output.rsplit(":", 1)[1])


def main():
    suffix = uuid.uuid4().hex[:12]
    pg = f"djm-demo-pg-{suffix}"
    s3 = f"djm-demo-s3-{suffix}"
    created = []
    started = time.monotonic()
    try:
        for name, args in [
            (
                pg,
                [
                    "-e",
                    "POSTGRES_USER=demo",
                    "-e",
                    "POSTGRES_PASSWORD=demo-local-only",
                    "-e",
                    "POSTGRES_DB=demo",
                    "-p",
                    "127.0.0.1::5432",
                    POSTGRES_IMAGE,
                ],
            ),
            (
                s3,
                [
                    "-e",
                    "MINIO_ROOT_USER=demo-access",
                    "-e",
                    "MINIO_ROOT_PASSWORD=demo-local-only",
                    "-p",
                    "127.0.0.1::9000",
                    MINIO_IMAGE,
                    "server",
                    "/data",
                ],
            ),
        ]:
            run("docker", "run", "-d", "--name", name, *args, capture_output=True)
            created.append(name)
        env = os.environ.copy()
        env.update(
            {
                "POSTGRES_HOST": "127.0.0.1",
                "POSTGRES_PORT": str(port(pg, "5432/tcp")),
                "POSTGRES_USER": "demo",
                "POSTGRES_PASSWORD": "demo-local-only",
                "POSTGRES_DB": "demo",
                "S3_ENDPOINT": f"http://127.0.0.1:{port(s3, '9000/tcp')}",
                "S3_BUCKET": "demo-raw",
                "AWS_ACCESS_KEY_ID": "demo-access",
                "AWS_SECRET_ACCESS_KEY": "demo-local-only",
                "AWS_REGION": "us-east-1",
            }
        )
        with tempfile.TemporaryDirectory(prefix="djm-demo-dbt-") as target:
            env["DBT_TARGET_PATH"] = target
            run(str(PYTHON), "-m", "scripts.demo_seed", env=env, cwd=ROOT)
            run(str(PYTHON), "-m", "ingestion.load", "--date", "2026-01-01", env=env, cwd=ROOT)
            run(str(DBT), "deps", "--profiles-dir", ".", env=env, cwd=ROOT / "dbt")
            run(str(DBT), "build", "--profiles-dir", ".", env=env, cwd=ROOT / "dbt")
            run(str(PYTHON), "-m", "scripts.demo_counts", env=env, cwd=ROOT)
        print(f"demo.completed elapsed_seconds={time.monotonic() - started:.1f}", flush=True)
    finally:
        for name in reversed(created):
            subprocess.run(["docker", "rm", "-f", name], check=False, capture_output=True)


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        print(f"demo.failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
