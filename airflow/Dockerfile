# Airflow + environnement séparé pour le pipeline (dbt a ses propres dépendances, isolées d'Airflow)
FROM apache/airflow:3.4.1-python3.12
USER root
RUN python -m venv /opt/pipeline && chown -R airflow: /opt/pipeline
USER airflow
COPY --chown=airflow:0 --chmod=0644 requirements.txt /tmp/requirements.txt
RUN /opt/pipeline/bin/pip install --no-cache-dir -r /tmp/requirements.txt
