# Qualité des données DHIS2 : région médicale de Dakar

Plateforme du mémoire « Pipeline de données et qualité des données de santé : cas des districts
sanitaires de Dakar ». Une instance DHIS2 locale (2.41.11, démo Sierra Leone) est peuplée avec la
région médicale de Dakar : 12 districts sanitaires et 165 formations publiques (carte sanitaire 2026),
3 jeux de données mensuels, 24 mois de données simulées avec anomalies et vérité terrain. Le pipeline
extrait ces données par l'API, calcule 6 indicateurs de qualité par district et par mois, les historise,
les évalue et les compare aux contrôles natifs de DHIS2.

Journal de bord (décisions, incidents, résultats) : [`docs/JOURNAL.md`](docs/JOURNAL.md).

## Préparer
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
docker compose up -d --wait          # entrepôt PostgreSQL du pipeline (port 5433)
```

## 1. Peupler DHIS2 (une fois)
```bash
python3 scripts/01_create_metadata.py                      # hiérarchie, éléments, jeux, règles
python3 scripts/02_simulate_and_push.py --rate 0.10 --replace
```
`--dry-run` (étape 1) et `--no-push` (étape 2) travaillent sans toucher à DHIS2. La vérité terrain
(`data/scenario_XX/truth_anomalies.csv`) n'est jamais envoyée à DHIS2 ni lue par le pipeline.

Donner à admin l'accès à Dakar (l'API le refuse, voir le journal) :
```bash
cd ~/Bureau/dhis2-core
docker compose exec -T db psql -U dhis -d dhis <<'SQL'
insert into usermembership (userinfoid, organisationunitid)
select u.userinfoid, o.organisationunitid from userinfo u, organisationunit o
where u.username = 'admin' and o.code = 'DK'
  and not exists (select 1 from usermembership m where m.userinfoid = u.userinfoid and m.organisationunitid = o.organisationunitid);
insert into userdatavieworgunits (userinfoid, organisationunitid)
select u.userinfoid, o.organisationunitid from userinfo u, organisationunit o
where u.username = 'admin' and o.code = 'DK'
  and not exists (select 1 from userdatavieworgunits m where m.userinfoid = u.userinfoid and m.organisationunitid = o.organisationunitid);
SQL
curl -s -u admin:district -X POST http://localhost:8080/api/maintenance/cacheClear
```

## 2. Lancer le pipeline
```bash
bash run_job.sh            # 1re fois : extraction complète ; ensuite : incrémentale
bash run_job.sh --full     # forcer une extraction complète
```
```
DHIS2 (API) -> extract_load.py : extraction + contrôles à la réception -> PostgreSQL (schéma raw)
  -> dbt : staging (vues) -> intermediate -> indicateurs -> historique  (+ 30 tests)
```
- **Extraction** : métadonnées et complétude en entier à chaque exécution (DHIS2 n'expose pas les
  complétudes supprimées) ; valeurs en incrémental (`lastUpdated`, `includeDeleted`).
- **Contrôles à la réception** (`scripts/reception_checks.py`) : champs, types, unicité de la clé,
  périodes, unités et éléments connus. En cas d'échec, rien n'est chargé et le rejet est journalisé.
- **Brut** : schéma `raw`, ajout seulement ; `raw.load_runs` journalise chaque exécution.
- **Indicateurs** (`indicateurs.qualite_district_mois`) : complétude des rapports, ponctualité,
  complétude des valeurs, valeurs aberrantes (score Z modifié), violations logiques, variations
  brusques (changement de niveau : médiane des 3 mois après / 3 mois avant).
- **Historisation** : `historique.historique_qualite_district_mois`, une copie par exécution ;
  `historique.qualite_a_date` pour retrouver un indicateur tel qu'il était connu à une date.
- Paramètres : `config/pipeline.yml` (fenêtre, niveaux, seuils).

## 3. Évaluer (protocole du mémoire, 2.6)
```bash
bash run_scenarios.sh             # scénarios 5, 10 et 20 % : simulation -> DHIS2 -> pipeline
                                  # -> idempotence -> évaluation -> comparaison DHIS2 -> synthèse
bash run_scenarios.sh 0.10        # un seul scénario
```
Ou étape par étape :
```bash
python3 scripts/evaluate.py --truth data/scenario_10         # face à la vérité terrain
python3 scripts/compare_native.py --truth data/scenario_10   # face aux contrôles natifs de DHIS2
python3 scripts/summarize.py                                 # results/synthese.md
```
Résultats dans `results/` : `evaluation_*`, `comparaison_native_*`, `idempotence.txt`, `synthese.md`.

## 4. Tests et intégration continue
```bash
python -m pytest           # 18 tests ; utilise une base séparée « entrepot_test »
```
- `tests/test_units.py` : identifiants, contrôles à la réception, simulation (reproductibilité).
- `tests/test_reference.py` : recette sur un petit jeu dont les indicateurs sont calculés à la main.
- `tests/test_end_to_end.py` : pipeline complet contre un faux DHIS2 (`tests/mock_dhis2.py`) :
  exactitude, idempotence, concordance.
- `.github/workflows/ci.yml` : les mêmes tests sur GitHub Actions, à chaque push.

## 5. Orchestration (Airflow)
```bash
echo "AIRFLOW_UID=$(id -u)" >> .env
docker compose --profile airflow up -d --build      # http://localhost:8090
```
DAG `qualite_donnees_dakar` : le 16 de chaque mois et chaque lundi à 6 h (heure de Dakar).
Tâches : extraction et contrôles, dbt staging, dbt indicateurs, historisation, puis évaluation et
comparaison avec DHIS2. Pour des données simulées, lancer le DAG avec le paramètre
`verite_terrain = data/scenario_10`.

## Traçabilité
Pour chaque exécution : une ligne dans `raw.load_runs` (run_id, mode, volumes, statut, message de
rejet), l'extraction brute dans `data/extractions/<run_id>/`, la sortie complète dans `logs/`, et un
instantané des indicateurs dans le schéma `historique`. Les décisions et les résultats sont consignés
dans `docs/JOURNAL.md`.
