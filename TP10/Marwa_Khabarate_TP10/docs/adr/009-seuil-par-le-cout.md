# ADR 009 · Choisir le seuil par le coût

30/12/2026 · Marwa Khabarate · G1

## Contexte
Sur 1 000 relevés de test, 136 correspondent à une panne. Une panne manquée coûte 10 000 DH et une fausse alerte 1 500 DH. L’atelier veut réduire la somme de ces deux coûts.

## Options étudiées

| Seuil | Alertes | Fausses alertes | Pannes ratées | Coût (DH) |
|---|---:|---:|---:|---:|
| 0,15 | 238 | 119 | 17 | 348 500 |
| 0,30 (initial) | 164 | 62 | 34 | 433 000 |
| 0,35 (meilleur F1) | 151 | 53 | 38 | 459 500 |
| 0,50 | 106 | 28 | 58 | 622 000 |

## Décision
Déclencher une alerte dès que la probabilité atteint 0,15. Parmi les 19 seuils testés par pas de 0,05, ce seuil minimise le coût estimé à 17 × 10 000 + 119 × 1 500 = 348 500 DH. À coût égal, le seuil supérieur limite le nombre d’alertes. Si les probabilités étaient parfaitement calibrées, l’équilibre se situerait à 1 500 / 11 500 ≈ 0,1304. Cette valeur ne fait pas partie de la grille.

## Conséquences
Par rapport à 0,30, l’équipe examine 74 alertes supplémentaires. Elle repère 17 pannes de plus et traite 57 fausses alertes de plus. Le gain net estimé atteint 84 500 DH pour 1 000 relevés. Une alerte sur deux reste fausse. Suivre la charge de travail et réviser le seuil si les coûts ou la fréquence des pannes changent. Confirmer le gain sur de nouvelles données, car le même échantillon a servi à choisir le seuil et à le mesurer.
