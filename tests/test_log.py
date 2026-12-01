"""Tests for the structured JSON logging helper (day 6).

The log is the only observability the pipeline has at 7am, so its shape is
worth pinning down: one JSON object per line, always carrying ``run_id``.
"""

from __future__ import annotations

import json
import logging
import os
import re

import pytest
from ingestion.log import JsonFormatter, JsonLogger, get_logger, new_run_id, run_id

RUN_ID_RE = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{6}$")


class _CaptureHandler(logging.Handler):
    """Collect formatted lines instead of printing them."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []
        self.setFormatter(JsonFormatter())

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))

    def last(self) -> dict:
        return json.loads(self.lines[-1])


@pytest.fixture()
def captured() -> tuple[JsonLogger, _CaptureHandler]:
    logger = logging.getLogger(f"{__name__}.{id(object())}")
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    handler = _CaptureHandler()
    logger.addHandler(handler)
    return JsonLogger(logger, {}), handler


def test_event_is_one_json_object_with_required_keys(captured, monkeypatch) -> None:
    monkeypatch.delenv("RUN_ID", raising=False)
    logger, handler = captured
    logger.info("load.partition", dt="2026-12-01", rows=32, inserted=0)

    assert len(handler.lines) == 1
    payload = handler.last()
    assert payload["event"] == "load.partition"
    assert payload["level"] == "info"
    assert payload["dt"] == "2026-12-01"
    assert payload["rows"] == 32
    assert payload["inserted"] == 0
    assert payload["ts"].endswith("Z")
    assert RUN_ID_RE.match(payload["run_id"])


def test_run_id_is_stable_within_a_process(captured, monkeypatch) -> None:
    monkeypatch.setenv("RUN_ID", "20261201T023000Z-abcdef")
    logger, handler = captured

    logger.info("scrape.start")
    logger.info("scrape.done")

    assert [json.loads(line)["run_id"] for line in handler.lines] == [
        "20261201T023000Z-abcdef",
        "20261201T023000Z-abcdef",
    ]


def test_run_id_is_generated_and_exported(monkeypatch) -> None:
    monkeypatch.delenv("RUN_ID", raising=False)
    generated = run_id()

    assert RUN_ID_RE.match(generated)
    assert os.environ["RUN_ID"] == generated
    assert run_id() == generated  # cached in the env, not regenerated


def test_new_run_ids_are_unique_and_time_ordered() -> None:
    ids = [new_run_id() for _ in range(20)]
    stamps = [run_id.split("-")[0] for run_id in ids]

    assert len(set(ids)) == 20
    assert all(RUN_ID_RE.match(run_id) for run_id in ids)
    assert stamps == sorted(stamps)  # the random suffix may tie, the stamp may not


def test_warning_and_debug_keep_their_level(captured) -> None:
    logger, handler = captured
    logger.warning("scrape.warning", detail="page 4 failed")
    logger.debug("scrape.job_kept", title="Backend Engineer")

    assert [json.loads(line)["level"] for line in handler.lines] == ["warning", "debug"]


def test_exception_is_reported_on_one_line(captured) -> None:
    logger, handler = captured
    try:
        raise ValueError("minio rejected the clock")
    except ValueError:
        logger.error("load.failed", dt="2026-12-01", exc_info=True)

    payload = handler.last()
    assert payload["event"] == "load.failed"
    assert "ValueError" in payload["error"]
    assert "\n" not in handler.lines[-1]


def test_unicode_is_not_escaped(captured) -> None:
    logger, handler = captured
    logger.info("scrape.job_kept", title="Kỹ sư Backend")

    assert handler.last()["title"] == "Kỹ sư Backend"
    assert "Kỹ sư Backend" in handler.lines[-1]


def test_get_logger_returns_a_json_logger() -> None:
    logger = get_logger("ingestion.test_get_logger")

    assert isinstance(logger, JsonLogger)
    assert logger.logger.name == "ingestion.test_get_logger"
