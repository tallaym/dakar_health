# Comparaison avec les contrôles natifs de DHIS2 : scenario_5

Fenêtre 2024-01-01 → 2025-12-31, score Z modifié au seuil 3.5.

| Contrôle | DHIS2 | Pipeline | Communes | Seulement DHIS2 | Seulement pipeline | Jaccard | Kappa |
|---|---|---|---|---|---|---|---|
| Violations logiques | 73 | 73 | 73 | 0 | 0 | 1.0 | 1.0 |
| Valeurs atypiques | 312 | 312 | 312 | 0 | 0 | 1.0 | 1.0 |

Valeurs atypiques sans le critère d'historique minimal du pipeline : 312 communes, Jaccard 1.0.

## Face à la vérité terrain

| Contrôle | Source | Détectées | Précision | Rappel |
|---|---|---|---|---|
| Violations logiques | dhis2 | 73 | 1.0 | 1.0 |
| Violations logiques | pipeline | 73 | 1.0 | 1.0 |
| Valeurs atypiques | dhis2 | 312 | 0.391 | 1.0 |
| Valeurs atypiques | pipeline | 312 | 0.391 | 1.0 |
