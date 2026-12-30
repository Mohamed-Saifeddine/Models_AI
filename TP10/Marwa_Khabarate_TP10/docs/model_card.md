# MaintAI · Fiche du modèle de prédiction de panne

Version : 1.0.0 · 30/12/2026 · G1 · Marwa Khabarate

## Ce que fait le modèle
Une régression logistique standardise quatre mesures et estime la probabilité de panne. Le technicien examine les alertes et décide de l’intervention.

## Données
Le générateur synthétique produit 5 000 relevés dont 678 pannes (13,56 % pour la cible failure). Le découpage stratifié réserve 4 000 lignes à l’entraînement et 1 000 au test.

| Variable | Mesure | Coefficient standardisé | Baisse d’AP par permutation |
|---|---|---:|---:|
| vibration_mm_s | Vibration (mm/s) | 2,164 | 0,519 |
| temperature_c | Température (°C) | 1,370 | 0,171 |
| load_pct | Charge (%) | 1,248 | 0,162 |
| runtime_hours | Durée de service (h) | 0,718 | 0,055 |

## Performances
Sur 136 pannes, le modèle en détecte 119 et en manque 17. Il classe correctement 745 des 864 relevés sans panne.

| Méthode | Rappel | Précision | F1 | Exactitude |
|---|---:|---:|---:|---:|
| MaintAI | 87,5 % | 50 % | 0,636 | 86,4 % |
| Jamais de panne | 0 % | 0 % par convention | 0 | 86,4 % |

## Seuil d'alerte
Seuil utilisé : 0,15

Le balayage minimise le coût à 348 500 DH pour 1 000 relevés, avec une panne manquée à 10 000 DH et une fausse alerte à 1 500 DH. Voir [ADR 009](adr/009-seuil-par-le-cout.md).

## Ce qui compte pour le modèle
Les coefficients et la baisse de précision moyenne (AP) par permutation classent les variables dans le même ordre, de la vibration à la durée de service. Pour une alerte donnée, /v1/explain détaille la contribution signée de chaque mesure au logit. Cette décomposition explique le calcul du score sans établir la cause physique de la panne.

## Limites
- Les données simulées ne couvrent pas la diversité d’un parc industriel.
- Le modèle ignore le type de machine et l’historique de maintenance.
- Les scores hors des plages d’entraînement sont incertains.
- Le seuil a été choisi sur le jeu de test. Une validation indépendante reste nécessaire.

## Usage prévu
Prioriser les contrôles en atelier dans le cadre du TP. Toute décision d’arrêt ou de remise en service exige une vérification humaine.
