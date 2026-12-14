# Évaluation face à la vérité terrain : scenario_10 (taux 0.1)

Exécution évaluée : `20261214T020105Z-46c1af`

## Indicateurs déterministes

| Mesure | Calculé | Vérité | Écart max par cellule |
|---|---|---|---|
| rapports manquants | 956 | 956 | 0 |
| rapports tardifs | 467 | 467 | 0 |
| valeurs manquantes | 704 | 704 | 0 |

Cellules district × jeu × mois en écart : 0 sur 864.

## Valeurs aberrantes

| Méthode | Seuil | Précision | Rappel | F1 |
|---|---|---|---|---|
| Z modifié | 3.5 | 0.4299 | 0.9915 | 0.5997 |
| Z classique | 3 | 0.8221 | 0.8851 | 0.8525 |

Balayage du seuil (Z modifié) :

| Seuil | Précision | Rappel | F1 |
|---|---|---|---|
| 2.5 | 0.2345 | 0.9957 | 0.3796 |
| 3.0 | 0.331 | 0.9915 | 0.4963 |
| 3.5 | 0.4299 | 0.9915 | 0.5997 |
| 4.0 | 0.4895 | 0.9872 | 0.6544 |
| 4.5 | 0.5537 | 0.9872 | 0.7095 |
| 5.0 | 0.5969 | 0.983 | 0.7428 |
| 6.0 | 0.6765 | 0.9787 | 0.8 |
| 7.0 | 0.7608 | 0.9745 | 0.8545 |
| 8.0 | 0.8114 | 0.9702 | 0.8837 |

Fausses alertes par élément : {'DK_CPN4': 67, 'DK_CONSULT': 66, 'DK_ACCOUCH': 43, 'DK_CPN1': 37, 'DK_PENTA1': 43, 'DK_PENTA3': 53}

## Violations logiques

Précision 1.0, rappel 1.0 (147 détectées ; dont 79 causées par une valeur aberrante).

## Variations brusques (6e indicateur)

Rapport de niveau 1.8 ; 57 ruptures évaluables sur 65 injectées.

| Référence | Précision | Rappel | F1 |
|---|---|---|---|
| Ruptures, mois exact | 0.2035 | 0.4035 | 0.2706 |
| Ruptures, à un mois près | 0.4867 | 0.9123 | 0.6348 |

Alertes situées sur ou juste après une valeur aberrante : 8.

## Classement des districts

Spearman facteur injecté / (1 - complétude des rapports) : 0.5035  
Spearman facteur injecté / (1 - ponctualité) : 0.6014  
Spearman facteur injecté / (1 - complétude des valeurs) : 0.951
