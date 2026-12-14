# Comparaison avec les contrôles natifs de DHIS2 : scenario_10

Fenêtre 2024-01-01 → 2025-12-31, score Z modifié au seuil 3.5.

| Contrôle | DHIS2 | Pipeline | Communes | Seulement DHIS2 | Seulement pipeline | Jaccard | Kappa |
|---|---|---|---|---|---|---|---|
| Violations logiques | 147 | 147 | 147 | 0 | 0 | 1.0 | 1.0 |
| Valeurs atypiques | 542 | 542 | 542 | 0 | 0 | 1.0 | 1.0 |

Valeurs atypiques sans le critère d'historique minimal du pipeline : 542 communes, Jaccard 1.0.

## Face à la vérité terrain

| Contrôle | Source | Détectées | Précision | Rappel |
|---|---|---|---|---|
| Violations logiques | dhis2 | 147 | 1.0 | 1.0 |
| Violations logiques | pipeline | 147 | 1.0 | 1.0 |
| Valeurs atypiques | dhis2 | 542 | 0.4299 | 0.9915 |
| Valeurs atypiques | pipeline | 542 | 0.4299 | 0.9915 |
