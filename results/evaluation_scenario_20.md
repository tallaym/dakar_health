# Évaluation face à la vérité terrain : scenario_20 (taux 0.2)

Exécution évaluée : `20261214T024123Z-95db83`

## Indicateurs déterministes

| Mesure | Calculé | Vérité | Écart max par cellule |
|---|---|---|---|
| rapports manquants | 1977 | 1977 | 0 |
| rapports tardifs | 920 | 920 | 0 |
| valeurs manquantes | 1264 | 1264 | 0 |

Cellules district × jeu × mois en écart : 0 sur 864.

## Valeurs aberrantes

| Méthode | Seuil | Précision | Rappel | F1 |
|---|---|---|---|---|
| Z modifié | 3.5 | 0.5261 | 0.9823 | 0.6852 |
| Z classique | 3 | 0.8954 | 0.7389 | 0.8097 |

Balayage du seuil (Z modifié) :

| Seuil | Précision | Rappel | F1 |
|---|---|---|---|
| 2.5 | 0.3407 | 0.9934 | 0.5073 |
| 3.0 | 0.4297 | 0.9867 | 0.5987 |
| 3.5 | 0.5261 | 0.9823 | 0.6852 |
| 4.0 | 0.5868 | 0.9801 | 0.7341 |
| 4.5 | 0.6476 | 0.9757 | 0.7785 |
| 5.0 | 0.6886 | 0.9735 | 0.8066 |
| 6.0 | 0.7491 | 0.9712 | 0.8459 |
| 7.0 | 0.8131 | 0.9624 | 0.8815 |
| 8.0 | 0.8509 | 0.9469 | 0.8963 |

Fausses alertes par élément : {'DK_CPN4': 85, 'DK_PENTA3': 85, 'DK_PENTA1': 74, 'DK_ACCOUCH': 47, 'DK_CONSULT': 71, 'DK_CPN1': 38}

## Violations logiques

Précision 1.0, rappel 1.0 (241 détectées ; dont 122 causées par une valeur aberrante).

## Variations brusques (6e indicateur)

Rapport de niveau 1.8 ; 79 ruptures évaluables sur 115 injectées.

| Référence | Précision | Rappel | F1 |
|---|---|---|---|
| Ruptures, mois exact | 0.1866 | 0.4937 | 0.2708 |
| Ruptures, à un mois près | 0.3636 | 0.8861 | 0.5156 |

Alertes situées sur ou juste après une valeur aberrante : 44.

## Classement des districts

Spearman facteur injecté / (1 - complétude des rapports) : 0.8601  
Spearman facteur injecté / (1 - ponctualité) : 0.9301  
Spearman facteur injecté / (1 - complétude des valeurs) : 0.8531
