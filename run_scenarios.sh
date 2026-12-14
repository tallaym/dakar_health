#!/usr/bin/env bash
# Protocole d'évaluation du mémoire (2.6) pour les 3 scénarios : pour chaque taux d'anomalies,
# simulation + envoi dans DHIS2 (remplace les données Dakar), job complet, idempotence,
# évaluation face à la vérité terrain, comparaison avec les contrôles natifs de DHIS2.
# Usage : bash run_scenarios.sh            (taux 0.05 0.10 0.20)
#         bash run_scenarios.sh 0.10       (un seul scénario)
set -euo pipefail
cd "$(dirname "$0")"
# .env complète l'environnement sans écraser ce qui est déjà défini (ex. dans Docker)
if [ -f .env ]; then
  while IFS='=' read -r k v; do
    [[ -z "$k" || "$k" == \#* ]] && continue
    if [ -z "${!k+x}" ]; then export "$k=$v"; fi
  done < .env
fi
mkdir -p logs results
LOG="logs/scenarios_$(date -u +%Y%m%dT%H%M%SZ).log"
exec > >(tee -a "$LOG") 2>&1
RATES="${*:-0.05 0.10 0.20}"
for rate in $RATES; do
  name="scenario_$(python3 -c "print(int(round($rate*100)))")"
  echo; echo "=================== $name (taux $rate) ==================="
  python3 scripts/02_simulate_and_push.py --rate "$rate" --replace
  bash run_job.sh
  h1=$(python3 scripts/table_hash.py)
  (cd dbt && DBT_PROFILES_DIR="$PWD" dbt run -q --vars "$(python3 ../scripts/dbt_vars.py)") > /dev/null
  h2=$(python3 scripts/table_hash.py)
  if [ "$h1" = "$h2" ]; then echo "idempotence : OK ($h1)"; else echo "idempotence : ÉCHEC ($h1 / $h2)"; exit 1; fi
  echo "$name $h1" >> results/idempotence.txt
  python3 scripts/evaluate.py --truth "data/$name"
  python3 scripts/compare_native.py --truth "data/$name"
done
python3 scripts/summarize.py
echo "terminé, log : $LOG"
