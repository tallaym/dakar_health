"""Orchestration du pipeline de qualité (Airflow 3).

Déclenchement : le 16 de chaque mois à 6 h (après le délai de ponctualité de 15 jours) et chaque
lundi à 6 h (pour capter les rapports transmis en retard), comme prévu au mémoire (1.3).

Tâches : extraction + contrôles à la réception -> couche staging -> intermédiaire et indicateurs
-> historisation ; puis, si un dossier de vérité terrain est donné en paramètre (données simulées),
évaluation et comparaison avec les contrôles natifs de DHIS2.
Une extraction rejetée par les contrôles fait échouer la 1re tâche : rien n'est calculé ensuite.
"""
import os
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Param

try:  # plusieurs horaires dans un seul DAG
    from airflow.timetables.trigger import MultipleCronTriggerTimetable
    SCHEDULE = MultipleCronTriggerTimetable("0 6 16 * *", "0 6 * * 1", timezone="Africa/Dakar")
except ImportError:  # repli : mensuel seulement
    SCHEDULE = "0 6 16 * *"

# chemins dans le conteneur (docker-compose.yml) ; modifiables pour un Airflow installé hors Docker
PROJET = os.getenv("PROJET_DIR", "/opt/projet")
PY = os.getenv("PIPELINE_PYTHON", "/opt/pipeline/bin/python")
DBT = os.getenv("PIPELINE_DBT", "/opt/pipeline/bin/dbt")
VARS = f'"$({PY} {PROJET}/scripts/dbt_vars.py)"'
# « buildable » : un test ne tourne qu'à l'étape où tous ses modèles parents sont construits
DBT_CMD = f"cd {PROJET}/dbt && {DBT} build --profiles-dir . --vars {VARS} --indirect-selection buildable --select"

with DAG(
    dag_id="qualite_donnees_dakar",
    description="Extraction DHIS2, indicateurs de qualité, historisation",
    schedule=SCHEDULE,
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    params={"verite_terrain": Param(None, type=["null", "string"],
                                    description="dossier du scénario simulé (ex. data/scenario_10), vide pour des données réelles")},
    tags=["dhis2", "qualite"],
) as dag:
    extraction = BashOperator(
        task_id="extraction_et_controles",
        bash_command=f"cd {PROJET} && {PY} scripts/extract_load.py",
        retries=0,  # un rejet des contrôles ne doit pas être relancé automatiquement
    )
    staging = BashOperator(task_id="dbt_staging", bash_command=f"{DBT_CMD} staging regles_coherence")
    indicateurs = BashOperator(task_id="dbt_indicateurs", bash_command=f"{DBT_CMD} intermediate marts")
    historisation = BashOperator(task_id="dbt_historisation", bash_command=f"{DBT_CMD} historique")
    evaluation = BashOperator(
        task_id="evaluation_verite_terrain",
        bash_command=(f'if [ -z "{{{{ params.verite_terrain or \'\' }}}}" ]; then echo "données réelles : pas d\'évaluation"; '
                      f'else cd {PROJET} && {PY} scripts/evaluate.py --truth "{{{{ params.verite_terrain or \'\' }}}}"; fi'),
    )
    comparaison = BashOperator(
        task_id="comparaison_dhis2_natif",
        bash_command=(f'cd {PROJET} && if [ -z "{{{{ params.verite_terrain or \'\' }}}}" ]; then {PY} scripts/compare_native.py; '
                      f'else {PY} scripts/compare_native.py --truth "{{{{ params.verite_terrain or \'\' }}}}"; fi'),
    )
    extraction >> staging >> indicateurs >> historisation >> [evaluation, comparaison]
