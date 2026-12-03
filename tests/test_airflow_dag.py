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
        def __init__(self, task_id, bash_command):
            self.task_id = task_id
            self.bash_command = bash_command
            self.next_task = None

        def __rshift__(self, other):
            self.next_task = other
            return other

    airflow = types.ModuleType("airflow")
    airflow.DAG = FakeDAG
    operators = types.ModuleType("airflow.operators")
    bash = types.ModuleType("airflow.operators.bash")
    bash.BashOperator = FakeTask
    monkeypatch.setitem(sys.modules, "airflow", airflow)
    monkeypatch.setitem(sys.modules, "airflow.operators", operators)
    monkeypatch.setitem(sys.modules, "airflow.operators.bash", bash)

    path = Path(__file__).resolve().parents[1] / "dags/job_market_pipeline.py"
    spec = importlib.util.spec_from_file_location("test_pipeline_dag", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.dag.options["schedule"] is None
    assert module.dag.options["catchup"] is False
    assert module.dag.options["max_active_runs"] == 1
    assert module.scrape.next_task is module.load
    assert module.load.next_task is module.dbt
    assert "ingestion.dag_partition" in module.scrape.bash_command
    assert "--date {{ ds }}" in module.scrape.bash_command
    assert "--date {{ ds }}" in module.load.bash_command
    assert "ingestion.load" in module.load.bash_command
    assert "dbt source freshness" in module.dbt.bash_command
    assert "dbt build" in module.dbt.bash_command
