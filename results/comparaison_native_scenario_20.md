# Comparaison avec les contrôles natifs de DHIS2 : scenario_20

Fenêtre 2024-01-01 → 2025-12-31, score Z modifié au seuil 3.5.

| Contrôle | DHIS2 | Pipeline | Communes | Seulement DHIS2 | Seulement pipeline | Jaccard | Kappa |
|---|---|---|---|---|---|---|---|
| Violations logiques | 241 | 241 | 241 | 0 | 0 | 1.0 | 1.0 |
| Valeurs atypiques | 844 | 844 | 844 | 0 | 0 | 1.0 | 1.0 |

Valeurs atypiques sans le critère d'historique minimal du pipeline : 844 communes, Jaccard 1.0.

## Face à la vérité terrain

| Contrôle | Source | Détectées | Précision | Rappel |
|---|---|---|---|---|
| Violations logiques | dhis2 | 241 | 1.0 | 1.0 |
| Violations logiques | pipeline | 241 | 1.0 | 1.0 |
| Valeurs atypiques | dhis2 | 844 | 0.5261 | 0.9823 |
| Valeurs atypiques | pipeline | 844 | 0.5261 | 0.9823 |
