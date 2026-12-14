#!/usr/bin/env bash
# Job complet (étapes 1 à 7) : extraction DHIS2 -> contrôles -> raw -> dbt (staging, indicateurs,
# tests, historisation).
# Usage : ./run_job.sh [--full]
set -euo pipefail
cd "$(dirname "$0")"
# .env complète l'environnement sans écraser ce qui est déjà défini (ex. dans Docker)
if [ -f .env ]; then
  while IFS='=' read -r k v; do
    [[ -z "$k" || "$k" == \#* ]] && continue
    if [ -z "${!k+x}" ]; then export "$k=$v"; fi
  done < .env
fi
export DBT_PROFILES_DIR="$PWD/dbt"
# trace : toute la sortie du job est aussi écrite dans logs/
mkdir -p logs
LOG="logs/job_$(date -u +%Y%m%dT%H%M%SZ).log"
exec > >(tee -a "$LOG") 2>&1
echo "job démarré $(date -u '+%Y-%m-%d %H:%M:%S') UTC, log : $LOG"

python3 scripts/extract_load.py "$@"

VARS=$(python3 scripts/dbt_vars.py)
cd dbt
dbt build --vars "$VARS"
