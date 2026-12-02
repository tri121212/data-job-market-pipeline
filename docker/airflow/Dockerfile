FROM apache/airflow:2.9.3-python3.12
USER airflow
COPY requirements.txt requirements-dbt.txt /tmp/pipeline-requirements/
RUN python -m venv /home/airflow/pipeline-venv \
    && /home/airflow/pipeline-venv/bin/pip install --no-cache-dir \
       -r /tmp/pipeline-requirements/requirements.txt \
       -r /tmp/pipeline-requirements/requirements-dbt.txt
