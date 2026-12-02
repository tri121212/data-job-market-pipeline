FROM apache/airflow:2.9.3-python3.12
USER root
RUN mkdir -p /opt/pipeline-requirements && chmod 755 /opt/pipeline-requirements
COPY --chmod=644 requirements.txt requirements-dbt.txt /opt/pipeline-requirements/
USER airflow
RUN python -m venv /home/airflow/pipeline-venv \
    && /home/airflow/pipeline-venv/bin/pip install --no-cache-dir \
       -r /opt/pipeline-requirements/requirements.txt \
       -r /opt/pipeline-requirements/requirements-dbt.txt
