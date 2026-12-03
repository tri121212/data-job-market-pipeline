"""Check orchestration without requiring Airflow in the development venv."""

import importlib.util
import sys
import types
from pathlib import Path


def test_dag_is_manual_and_tasks_are_ordered(monkeypatch):
    class FakeDAG:
        def __init__(self, **kwargs):
            self.options = kwargs

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    class FakeTask:
        def __init__(self, task_id, bash_command, **kwargs):
            self.task_id = task_id
            self.bash_command = bash_command
            self.next_task = None
            self.options = kwargs

        def __rshift__(self, other):
            self.next_task = other
            return other

    class FakeTimetable:
        def __init__(self, cron, timezone):
            self.cron = cron
            self.timezone = timezone

    airflow = types.ModuleType("airflow")
    airflow.DAG = FakeDAG
    operators = types.ModuleType("airflow.operators")
    bash = types.ModuleType("airflow.operators.bash")
    bash.BashOperator = FakeTask
    timetables = types.ModuleType("airflow.timetables")
    trigger = types.ModuleType("airflow.timetables.trigger")
    trigger.CronTriggerTimetable = FakeTimetable
    monkeypatch.setitem(sys.modules, "airflow", airflow)
    monkeypatch.setitem(sys.modules, "airflow.operators", operators)
    monkeypatch.setitem(sys.modules, "airflow.operators.bash", bash)
    monkeypatch.setitem(sys.modules, "airflow.timetables", timetables)
    monkeypatch.setitem(sys.modules, "airflow.timetables.trigger", trigger)
    monkeypatch.delenv("DJM_AIRFLOW_ENABLE_SCHEDULE", raising=False)
    monkeypatch.delenv("DJM_ALERT_EMAIL", raising=False)

    path = Path(__file__).resolve().parents[1] / "dags/job_market_pipeline.py"
    spec = importlib.util.spec_from_file_location("test_pipeline_dag", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.dag.options["schedule"] is None
    assert module.dag.options["catchup"] is False
    assert module.dag.options["default_args"]["email_on_failure"] is False
    assert module.dag.options["default_args"]["email"] == []
    assert module.dag.options["default_args"]["email_on_retry"] is False
    assert module.dag.options["default_args"]["retries"] == 3
    assert module.dag.options["default_args"]["retry_delay"].total_seconds() == 300
    assert module.dag.options["max_active_runs"] == 1
    assert module.scrape.next_task is module.load
    assert module.load.next_task is module.dbt
    assert "ingestion.dag_partition" in module.scrape.bash_command
    assert "--date {{ ds }}" in module.scrape.bash_command
    assert "--date {{ ds }}" in module.load.bash_command
    assert "ingestion.load" in module.load.bash_command
    assert "dbt source freshness" in module.dbt.bash_command
    assert "dbt build" in module.dbt.bash_command
    assert module.dbt.options["sla"].total_seconds() == 3600

    monkeypatch.setenv("DJM_AIRFLOW_ENABLE_SCHEDULE", "1")
    monkeypatch.setenv("DJM_ALERT_EMAIL", "test@example.invalid")
    spec.loader.exec_module(module)
    assert module.dag.options["default_args"]["email"] == ["test@example.invalid"]
    assert module.dag.options["default_args"]["email_on_failure"] is True
    assert module.dag.options["schedule"].cron == "0 23 * * *"
    assert str(module.dag.options["schedule"].timezone) == "Asia/Ho_Chi_Minh"
    assert module.dag.options["catchup"] is False
