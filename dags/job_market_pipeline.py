"""Manually orchestrate the existing TopDev pipeline."""

from datetime import datetime
from zoneinfo import ZoneInfo

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="job_market_pipeline",
    start_date=datetime(2026, 1, 1, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["job-market", "manual"],
) as dag:
    scrape = BashOperator(
        task_id="scrape",
        bash_command=(
            "cd /opt/pipeline && /home/airflow/pipeline-venv/bin/python "
            "-m ingestion.dag_partition --date {{ ds }} --pages 1"
        ),
    )
    load = BashOperator(
        task_id="load",
        bash_command=(
            "cd /opt/pipeline && /home/airflow/pipeline-venv/bin/python "
            "-m ingestion.load --date {{ ds }}"
        ),
    )
    dbt = BashOperator(
        task_id="dbt",
        bash_command=(
            "cd /opt/pipeline/dbt && "
            "/home/airflow/pipeline-venv/bin/dbt deps --profiles-dir . && "
            "/home/airflow/pipeline-venv/bin/dbt source freshness --profiles-dir . && "
            "/home/airflow/pipeline-venv/bin/dbt build --profiles-dir ."
        ),
    )
    scrape >> load >> dbt
