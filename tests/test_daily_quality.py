"""Exercise quality checks and selection of completed daily runs."""

from datetime import UTC, datetime, timedelta

from scripts.daily_quality import current_load_rows, evaluate, successful_load_rows


def test_quality_checks_counts_freshness_and_drop():
    now = datetime.now(UTC)
    assert not evaluate(113, now, now, 38, 29)
    assert len(evaluate(0, now - timedelta(hours=25), now, 6, 10)) == 3
    assert not evaluate(1, now, now, 7, 10)
    assert evaluate(1, now + timedelta(minutes=6), now, 7, 10)
    assert evaluate(1, now, now, None, None)


def test_baseline_uses_last_successful_run_only(tmp_path):
    path = tmp_path / "daily.log"
    path.write_text(
        'start: first\n{"event":"load.done","rows":29,"run_id":"first"}\n'
        'done: first\nstart: second\n{"event":"load.done","rows":2,"run_id":"second"}\n'
        "ERROR: failure\n",
        encoding="utf-8",
    )
    assert successful_load_rows(path) == 29
    assert current_load_rows(path, "second") == 2
    assert current_load_rows(path, "missing") is None
    assert successful_load_rows(tmp_path / "missing") is None
