# Évaluation face à la vérité terrain : scenario_5 (taux 0.05)

Exécution évaluée : `20261214T022941Z-d1fff6`

## Indicateurs déterministes

| Mesure | Calculé | Vérité | Écart max par cellule |
|---|---|---|---|
| rapports manquants | 451 | 451 | 0 |
| rapports tardifs | 269 | 269 | 0 |
| valeurs manquantes | 375 | 375 | 0 |

Cellules district × jeu × mois en écart : 0 sur 864.

## Valeurs aberrantes

| Méthode | Seuil | Précision | Rappel | F1 |
|---|---|---|---|---|
| Z modifié | 3.5 | 0.391 | 1.0 | 0.5622 |
| Z classique | 3 | 0.7647 | 0.959 | 0.8509 |

Balayage du seuil (Z modifié) :

| Seuil | Précision | Rappel | F1 |
|---|---|---|---|
| 2.5 | 0.1497 | 1.0 | 0.2604 |
| 3.0 | 0.2585 | 1.0 | 0.4108 |
| 3.5 | 0.391 | 1.0 | 0.5622 |
| 4.0 | 0.488 | 1.0 | 0.6559 |
| 4.5 | 0.581 | 1.0 | 0.7349 |
| 5.0 | 0.6489 | 1.0 | 0.7871 |
| 6.0 | 0.7305 | 1.0 | 0.8443 |
| 7.0 | 0.7961 | 0.9918 | 0.8832 |
| 8.0 | 0.8643 | 0.9918 | 0.9237 |

Fausses alertes par élément : {'DK_ACCOUCH': 27, 'DK_CONSULT': 26, 'DK_PENTA1': 32, 'DK_PENTA3': 39, 'DK_CPN1': 30, 'DK_CPN4': 36}

## Violations logiques

Précision 1.0, rappel 1.0 (73 détectées ; dont 39 causées par une valeur aberrante).

## Variations brusques (6e indicateur)

Rapport de niveau 1.8 ; 28 ruptures évaluables sur 32 injectées.

| Référence | Précision | Rappel | F1 |
|---|---|---|---|
| Ruptures, mois exact | 0.2029 | 0.5 | 0.2887 |
| Ruptures, à un mois près | 0.4493 | 1.0 | 0.62 |

Alertes situées sur ou juste après une valeur aberrante : 3.

## Classement des districts

Spearman facteur injecté / (1 - complétude des rapports) : 0.7622  
Spearman facteur injecté / (1 - ponctualité) : 0.8392  
Spearman facteur injecté / (1 - complétude des valeurs) : 0.9161
