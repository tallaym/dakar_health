# Journal de bord du projet

Trace chronologique des décisions, actions, résultats et incidents, pour la rédaction du mémoire
(chapitre III et annexes). Heures en heure de Dakar (UTC+0). Chaque exécution du job laisse en plus :
une ligne dans `raw.load_runs`, l'extraction brute dans `data/extractions/<run_id>/`, un log dans
`logs/`, et un instantané des indicateurs dans `historique.historique_qualite_district_mois`.

## 2026-12-13 : instance DHIS2 locale

- **Décision** : utiliser une instance DHIS2 locale (Docker, base de démonstration Sierra Leone)
  plutôt que play.dhis2.org, pour maîtriser les données et pouvoir y écrire.
- Installation dans `~/Bureau/dhis2-core` (`docker-compose.yml` officiel de dhis2-core),
  http://localhost:8080.
- **Incidents et corrections** :
  - le compose utilise `DB_USERNAME` comme mot de passe Postgres : fixer `DB_USERNAME=DB_PASSWORD=dhis` ;
  - l'image 2.41.0 refuse le dump 2.41 récent (FlywayValidateException, puis 404 Tomcat) :
    utiliser `dhis2/core:2.41.11`.
- Ports occupés par DHIS2 : 5432 et 5434. L'entrepôt du pipeline utilisera donc 5433.

## 2026-12-13 : repartir de zéro

- **Décision** : ne pas retravailler l'ancien dépôt `dhis2-quality-platform` (CSV simulés chargés
  directement) ; nouveau projet `~/Bureau/dhis2-dakar` où DHIS2 est la vraie source.
- **Décision** : d'abord peupler DHIS2, ensuite construire le pipeline.

## 2026-12-13 : peuplement de DHIS2 (scripts 01 et 02)

- `scripts/01_create_metadata.py` crée par l'API (`/api/metadata`) :
  - la région médicale de Dakar (code `DK`), nouvelle racine de la hiérarchie ;
  - les 12 districts sanitaires et 165 formations publiques (26 CS, 139 PS), d'après la carte
    sanitaire 2026 (Tome 2, tableau 11) ;
  - 6 éléments de données sans désagrégation, 3 jeux de données mensuels (délai 15 jours) ;
  - 2 règles de validation (Penta 3 ≤ Penta 1, CPN 4 ≤ CPN 1).
  Résultat : 189 objets créés, statut OK.
- **Choix** : éléments propres à Dakar plutôt que ceux de la démo, ventilés par âge ou stratégie.
  UID dérivés des codes, donc le script est rejouable sans doublons.
- **Incident** : l'API refuse d'ajouter la racine Dakar au périmètre de l'utilisateur admin
  (E7617, « not in hierarchy of current user »). **Correction** : insertion SQL dans
  `usermembership` et `userdatavieworgunits` (voir README), puis vidage du cache.
- **Incident** : `pip install` refusé par Debian (PEP 668). **Correction** : environnement virtuel `.venv`.
- `scripts/02_simulate_and_push.py --rate 0.10 --replace` : 24 mois (2024-01 à 2025-12), graine 42.
  21 148 valeurs et 10 924 rapports complétés envoyés, 0 conflit. Vérité terrain gardée dans
  `data/scenario_10/truth_anomalies.csv` (2 509 anomalies : 506 rapports manquants, 450 en rétention
  prolongée, 467 tardifs, 704 valeurs manquantes, 235 aberrantes, 147 violations logiques).
- **Vérification** : DHIS2 conserve les dates de complétude simulées (ex. 2024-02-08), ce qui rend
  la ponctualité mesurable.

## 2026-12-14 : pipeline, étapes 1 à 6

- **Décision** : outils du mémoire : Python, PostgreSQL, dbt, puis Airflow, Docker Compose,
  pytest, GitHub Actions.
- Prétraitement : contrôles de structure seulement, aucune correction ni imputation (mémoire, 1.4).
- `run_job.sh` : extraction (complète, puis incrémentale par `lastUpdated`), contrôles à la
  réception, chargement brut `raw`, puis `dbt build` (staging, intermediate, indicateurs, tests).
- **Incidents et corrections** :
  - connexion refusée juste après `docker compose up` : l'entrepôt démarrait encore. Ajout d'une
    attente automatique (`scripts/settings.py`) et de `--wait` ;
  - dbt 1.11 plante sous Python 3.14 (mashumaro, « UnserializableField ») : passage à
    dbt-core 1.12 et mashumaro ≥ 3.17 ;
  - avertissement dbt sur l'ancienne syntaxe des tests `relationships` : passage à `arguments:`.
- **Résultat** (00:34) : 1re extraction complète (178 unités, 21 148 valeurs, 10 924 complétudes),
  dbt 49/49 au vert.

## 2026-12-14 : étapes 7 à 9

- Historisation : modèle dbt incrémental `historique_qualite_district_mois`. Chaque exécution ajoute
  ses lignes (`run_id`, date d'extraction), et une relance sans nouvelle extraction n'ajoute rien.
- `scripts/evaluate.py` (vérité terrain) et `scripts/compare_native.py` (contrôles natifs DHIS2 :
  `dataAnalysis/validationRules` et `outlierDetection` MOD_Z_SCORE, district par district).
- **Résultats** (scénario 10 %, exécution `20261214T004541Z-b5a8e1`, 01:12) :
  - indicateurs déterministes : 0 cellule en écart sur 864 (956 / 467 / 704 exactement) ;
  - valeurs aberrantes (Z modifié 3,5) : précision 0,583, rappel 1,0, F1 0,737. Au seuil 5 :
    précision 0,813, rappel 1,0. Z classique (seuil 3) : F1 0,858 ;
  - violations logiques : précision 1,0, rappel 1,0 (147, dont 79 dues à une valeur aberrante) ;
  - classement des districts (Spearman avec le facteur injecté) : complétude des valeurs 0,95,
    ponctualité 0,60, complétude des rapports 0,50 ;
  - DHIS2 natif et pipeline : accord total (Jaccard 1,0) sur les 147 violations et les
    403 valeurs atypiques.
- **Interprétation** : le pipeline reproduit fidèlement les contrôles natifs. Son apport tient aux
  taux par district et par mois, à l'historique, aux tests et à l'évaluation contre une vérité
  terrain. Le seuil de 3,5 génère beaucoup de fausses alertes sur les séries dispersées (CPN 4, Penta 3).

## 2026-12-14 : 6e indicateur, scénarios, tests, CI, Airflow

- **Traçabilité** : ajout de ce journal ; chaque `run_job.sh` et `run_scenarios.sh` écrit sa sortie
  complète dans `logs/`.
- **6e indicateur, variations brusques** :
  - 1re version : variation d'un mois à l'autre supérieure à 50 %. Sur le scénario 10 %, elle
    donne 1 400 alertes pour 50 ruptures (précision 0,035), à cause du bruit mensuel des petites
    séries et des sauts aller-retour des valeurs aberrantes. **Abandonnée.**
  - **Version retenue** : changement de niveau. On compare la médiane des 3 valeurs à partir du
    mois t à celle des 3 précédentes, avec un rapport de 1,8 et un plancher de 10. On ne garde que
    le point le plus marqué parmi t-1, t et t+1. Les médianes neutralisent une valeur aberrante isolée.
  - Pour l'évaluer, la simulation injecte des **ruptures de niveau** : la série est multipliée par
    0,25-0,45 ou 2-3 à partir d'un mois. Elles utilisent un générateur aléatoire séparé (graine 43),
    ce qui laisse toutes les autres anomalies identiques (vérifié par un test). Scénario 10 % :
    65 ruptures dont 57 évaluables.
  - Résultat (scénario 10 %, faux DHIS2) : à un mois près, précision 0,49, rappel 0,91, F1 0,63.
    Au mois exact : 0,20 / 0,40, car l'emplacement exact est ambigu à ±1 mois avec des médianes.
    Un plancher de 20 donne 0,60 / 0,70 : 10 est conservé (rappel prioritaire).
  - Effet secondaire attendu : les ruptures sont aussi signalées par le score Z modifié. Face à la
    seule vérité « valeur aberrante », sa précision passe de 0,58 à 0,43.
- **Évaluation** : ajout du kappa de Cohen (concordance DHIS2/pipeline) et de la vérification
  d'idempotence (empreinte MD5 des indicateurs avant et après une 2e exécution de dbt).
- `run_scenarios.sh` enchaîne le protocole 2.6 pour les 3 scénarios. `summarize.py` produit
  `results/synthese.md`.
- **Tests** : 18 tests pytest, tous au vert :
  - unitaires ;
  - jeu de référence calculé à la main : 2 formations, 2 mois, valeurs attendues retrouvées exactement ;
  - bout en bout contre un faux DHIS2 : exactitude, idempotence, Jaccard 1,0.
- **CI** : `.github/workflows/ci.yml` (Postgres en service, Python 3.13, pytest). Pas encore exécuté
  sur GitHub : le dépôt n'y est pas encore publié.
- **Airflow 3.4.1** : DAG `qualite_donnees_dakar`, mensuel (le 16) et hebdomadaire (le lundi), en
  6 tâches. Testé avec `airflow dags test` contre le faux DHIS2 : 6 tâches au vert (dbt 25 + 26 + 4).
  - **Incident** : le test d'historique était lancé dès l'étape staging (sélection indirecte de dbt).
    **Correction** : `--indirect-selection buildable`.

## 2026-12-14 (vers 02:00) : protocole complet sur le vrai DHIS2 (scénarios 5, 10, 20 %)

- Commande : `./run_scenarios.sh` (journal `logs/scenarios_20261214T015424Z.log`).
- Pour chaque scénario : suppression puis renvoi des données Dakar dans DHIS2 (`--replace`,
  importStrategy DELETE vérifié sur le vrai DHIS2), job complet, contrôle d'idempotence,
  évaluation, comparaison native. dbt : 55/55 au vert dans les 3 scénarios. Idempotence OK.
- Empreintes MD5 des indicateurs : scénario 5 ebac4dec…, 10 e3a2ce6f…, 20 ec8cdaa7….

| Scénario | Écart déterministe | Z modifié 3,5 P/R/F1 | Z classique P/R/F1 | Violations P/R | Variations ±1 mois P/R/F1 | Spearman rapports / ponctualité / valeurs |
|---|---|---|---|---|---|---|
| 5 % | 0/864 | 0,391/1,0/0,562 | 0,765/0,959/0,851 | 1/1 | 0,449/1,0/0,62 | 0,76 / 0,84 / 0,92 |
| 10 % | 0/864 | 0,430/0,992/0,600 | 0,822/0,885/0,853 | 1/1 | 0,487/0,912/0,635 | 0,50 / 0,60 / 0,95 |
| 20 % | 0/864 | 0,526/0,982/0,685 | 0,895/0,739/0,810 | 1/1 | 0,364/0,886/0,516 | 0,86 / 0,93 / 0,85 |

- Concordance avec les contrôles natifs DHIS2 (Jaccard / kappa) : 1,0 / 1,0 pour les violations et
  les valeurs atypiques dans les 3 scénarios (73/312, 147/542, 241/844).
- Lecture :
  - Complétude et ponctualité sont exactes : le calcul est déterministe, l'écart est nul.
  - Le pipeline retrouve exactement les contrôles natifs de DHIS2 : il est validé par la référence.
  - Le Z modifié à 3,5 garde un rappel proche de 1 mais une précision faible. Une partie de ses
    « faux positifs » sont les ruptures injectées, et le balayage montre qu'un seuil de 6 à 8 est meilleur.
  - Le Z classique a le meilleur F1, mais son rappel baisse quand la contamination augmente
    (0,74 à 20 %), car la moyenne et l'écart-type sont tirés par les anomalies. C'est l'argument du
    mémoire en faveur des statistiques robustes.
  - Les variations brusques sont bien rappelées (0,89 à 1,0) avec une précision moyenne (0,36 à 0,49).
  - Le Spearman n'est pas monotone : à 10 %, la rétention prolongée tirée au hasard touche fort
    quelques districts et brouille le classement.

## 2026-12-14 (vers 02:50) : premier build de l'image Airflow

- **Incident** : `docker compose --profile airflow up -d --build` échoue à l'étape pip :
  `Permission denied: '/tmp/requirements.txt'`. Le fichier copié garde des droits restreints
  sur le PC, et l'utilisateur `airflow` de l'image ne peut pas le lire.
- **Correction** : `COPY --chown=airflow:0 --chmod=0644 requirements.txt /tmp/requirements.txt`.
- Le build passe ensuite (pip 50 s), mais le conteneur ne démarre pas :
  `Bind for 127.0.0.1:8081 failed: port is already allocated`. Le port 8081 est déjà pris sur le PC.
- **Correction** : port de l'interface Airflow réglable par `AIRFLOW_PORT`, 8090 par défaut.
- **Incident** : dans l'interface Airflow 3, le paramètre `verite_terrain` (chaîne vide par défaut)
  était exigé au déclenchement. **Correction** : `Param(None, type=["null", "string"])`, et
  `{{ params.verite_terrain or '' }}` dans les commandes. Champ vide = données réelles.
- **Incident** : la tâche `extraction_et_controles` échoue : `DHIS2 injoignable à
  http://host.docker.internal:8080 ([Errno 111] Connection refused)`. Le docker-compose de DHIS2
  publie le port 8080 sur 127.0.0.1 seulement, donc pas joignable depuis un autre conteneur par l'hôte.
- **Correction** : le conteneur Airflow rejoint le réseau Docker de DHIS2 (`dhis2-core_default`,
  réglable par `DHIS2_NETWORK`) et appelle `http://web:8080` (réglable par `AIRFLOW_DHIS2_URL`).
- Après correction, le conteneur Airflow joint DHIS2 (`http://web:8080`, code 200) et le DAG
  `qualite_donnees_dakar` est relancé depuis l'interface (http://localhost:8090).
