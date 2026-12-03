"""Manually orchestrate the existing TopDev pipeline."""

import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.timetables.trigger import CronTriggerTimetable

alert_email = os.getenv("DJM_ALERT_EMAIL", "").strip()
default_args = {
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
    "email": [alert_email] if alert_email else [],
    "email_on_failure": bool(alert_email),
    "email_on_retry": False,
}

timezone = ZoneInfo("Asia/Ho_Chi_Minh")
schedule = (
    CronTriggerTimetable("0 23 * * *", timezone=timezone)
    if os.getenv("DJM_AIRFLOW_ENABLE_SCHEDULE") == "1"
    else None
)

with DAG(
    dag_id="job_market_pipeline",
    start_date=datetime(2026, 1, 1, tzinfo=timezone),
    schedule=schedule,
    default_args=default_args,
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
        sla=timedelta(hours=1),
        bash_command=(
            "cd /opt/pipeline/dbt && "
            "/home/airflow/pipeline-venv/bin/dbt deps --profiles-dir . && "
            "/home/airflow/pipeline-venv/bin/dbt source freshness --profiles-dir . && "
            "/home/airflow/pipeline-venv/bin/dbt build --profiles-dir ."
        ),
    )
    scrape >> load >> dbt
