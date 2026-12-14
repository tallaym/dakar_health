# Synthèse des scénarios

## Exactitude des indicateurs déterministes

| Scénario | Cellules en écart | Rapports manquants (calc./vérité) | Tardifs | Valeurs manquantes |
|---|---|---|---|---|
| scenario_5 | 0 / 864 | 451 / 451 | 269 / 269 | 375 / 375 |
| scenario_10 | 0 / 864 | 956 / 956 | 467 / 467 | 704 / 704 |
| scenario_20 | 0 / 864 | 1977 / 1977 | 920 / 920 | 1264 / 1264 |

## Détection (précision / rappel / F1)

| Scénario | Aberrantes Z modifié | Aberrantes Z classique | Violations logiques | Variations brusques (± 1 mois) |
|---|---|---|---|---|
| scenario_5 | 0.391 / 1.0 / 0.5622 | 0.7647 / 0.959 / 0.8509 | 1.0 / 1.0 / 1.0 | 0.4493 / 1.0 / 0.62 |
| scenario_10 | 0.4299 / 0.9915 / 0.5997 | 0.8221 / 0.8851 / 0.8525 | 1.0 / 1.0 / 1.0 | 0.4867 / 0.9123 / 0.6348 |
| scenario_20 | 0.5261 / 0.9823 / 0.6852 | 0.8954 / 0.7389 / 0.8097 | 1.0 / 1.0 / 1.0 | 0.3636 / 0.8861 / 0.5156 |

## Concordance avec DHIS2

| Scénario | Violations : Jaccard / kappa | Valeurs atypiques : Jaccard / kappa |
|---|---|---|
| scenario_5 | 1.0 / 1.0 | 1.0 / 1.0 |
| scenario_10 | 1.0 / 1.0 | 1.0 / 1.0 |
| scenario_20 | 1.0 / 1.0 | 1.0 / 1.0 |

## Classement des districts (Spearman avec le facteur de qualité injecté)

| Scénario | Complétude rapports | Ponctualité | Complétude valeurs |
|---|---|---|---|
| scenario_5 | 0.7622 | 0.8392 | 0.9161 |
| scenario_10 | 0.5035 | 0.6014 | 0.951 |
| scenario_20 | 0.8601 | 0.9301 | 0.8531 |

## Idempotence (empreinte MD5 identique après une 2e exécution de dbt)

```
scenario_5 ebac4decf5b29260a21a3ff77949ee63
scenario_10 e3a2ce6fac41992e397635c819254976
scenario_20 ec8cdaa7f04bda7023e3aede2c506763
scenario_5 ebac4decf5b29260a21a3ff77949ee63
scenario_10 e3a2ce6fac41992e397635c819254976
scenario_20 ec8cdaa7f04bda7023e3aede2c506763
```
