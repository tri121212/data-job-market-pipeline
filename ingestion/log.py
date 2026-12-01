"""Structured JSON logging shared by every ingestion entry point.

Why one JSON object per line on stdout instead of pretty text: the whole
pipeline runs unattended from ``launchd`` with all stages appended to a single
file. JSON keeps that file machine-readable, so a morning failure can be
filtered instead of scrolled:

    jq 'select(.run_id == "20261201T023000Z-4f2a1c")' logs/pipeline-2026-12-01.log
    jq 'select(.event | startswith("load."))' logs/pipeline-*.log

A run id is read from ``RUN_ID`` when the shell exports one, so every stage of
one pipeline run (scrape, load, dbt) shares it; otherwise a fresh one is made
per process and exported for child processes.

Usage:
    from .log import get_logger

    log = get_logger(__name__)
    log.info("load.partition", dt=dt, rows=32, inserted=0, updated=32)
    log.warning("scrape.warning", detail=f"{url}: timeout")
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import UTC, datetime
from typing import Any

# kwargs that belong to logging itself, not to the event payload
_PASSTHROUGH = {"exc_info", "stack_info", "stacklevel", "extra"}


def new_run_id() -> str:
    """Return a sortable, collision-safe id such as ``20261201T023000Z-4f2a1c``."""
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{uuid.uuid4().hex[:6]}"


def run_id() -> str:
    """Return this process's run id, creating and exporting one if needed."""
    current = os.getenv("RUN_ID")
    if current:
        return current
    current = new_run_id()
    os.environ["RUN_ID"] = current
    return current


class JsonFormatter(logging.Formatter):
    """Render a log record as a single JSON object (one line)."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": (
                datetime.fromtimestamp(record.created, UTC)
                .isoformat(timespec="milliseconds")
                .replace("+00:00", "Z")
            ),
            "level": record.levelname.lower(),
            "run_id": getattr(record, "run_id", None) or run_id(),
            "event": record.getMessage(),
        }
        payload.update(getattr(record, "fields", {}))
        if record.exc_info:
            # keep one line: the last traceback line carries the exception itself
            payload["error"] = self.formatException(record.exc_info).strip().splitlines()[-1]
        return json.dumps(payload, ensure_ascii=False, default=str)


class JsonLogger(logging.LoggerAdapter):
    """Logger whose keyword arguments become fields of the JSON event.

    ``log.info("load.partition", dt=dt, rows=3)`` emits
    ``{"event": "load.partition", "dt": ..., "rows": 3, ...}``.
    """

    def process(self, msg: str, kwargs: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        fields = {key: kwargs.pop(key) for key in list(kwargs) if key not in _PASSTHROUGH}
        extra = kwargs.setdefault("extra", {})
        extra["fields"] = fields
        extra["run_id"] = run_id()
        return msg, kwargs


def get_logger(name: str = "ingestion") -> JsonLogger:
    """Return a JSON logger writing to stdout (configured once per logger)."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
        logger.propagate = False
    return JsonLogger(logger, {})
