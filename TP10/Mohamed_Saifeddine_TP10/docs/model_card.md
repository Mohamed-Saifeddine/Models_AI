# Fiche du modèle : MaintAI, prédiction de panne

Version : 1.0.0 · Date : 30/12/2026 · Équipe : Mohamed Saifeddine, Sara Hajdaoui, Ilyas Edhoum, Marwa Khabarate

## Ce que fait le modèle
Le modèle reçoit un relevé de quatre mesures de capteurs d'une machine industrielle et retourne une probabilité estimée de panne (entre 0 et 1) ainsi qu'une alerte booléenne lorsque cette probabilité atteint le seuil configuré. Il s'agit d'une régression logistique précédée d'une standardisation (`StandardScaler` + `LogisticRegression`). La décision finale d'inspection ou d'arrêt de la machine appartient toujours au technicien ou au chef d'atelier.

## Données
Les données sont synthétiques (`python -m maintai.dataset`, graine `SEED = 42`), générées pour représenter 5 000 relevés de capteurs. Les quatre variables d'entrée sont :
- `temperature_c` : température du moteur (°C)
- `vibration_mm_s` : vitesse de vibration (mm/s)
- `load_pct` : charge en % de la capacité nominale (%)
- `runtime_hours` : heures de fonctionnement cumulées (h)

La variable cible est `failure` (0 = machine saine, 1 = panne), avec un taux de panne d'environ 13,6 % (136 pannes sur 1 000 relevés dans le jeu de test). Le jeu est découpé de façon stratifiée en 80 % entraînement (4 000 relevés) et 20 % test (1 000 relevés).

## Performances
Sur le jeu de test (1 000 relevés, 136 pannes réelles), au seuil retenu de 0,15 :
- **Rappel** : 0,875 (119 pannes détectées sur 136 ; 17 pannes ratées) vs 0,000 pour la baseline « jamais de panne ».
- **Précision** : 0,500 (119 vraies pannes sur 238 alertes ; 119 fausses alertes) vs 0,000 pour la baseline.
- **F1** : 0,636 vs 0,000 pour la baseline.
- **Exactitude** : 0,864, identique à la baseline « jamais de panne » (0,864), ce qui confirme que l'exactitude ne suffit pas sur des données déséquilibrées.

## Seuil d'alerte
Seuil utilisé : 0,15

Ce seuil a été choisi par analyse de coût (ADR 009) avec une panne ratée évaluée à 10 000 DH et une fausse alerte à 1 500 DH (seuil théorique : 0,130). Sur 1 000 relevés, il coûte **348 500 DH**, contre **433 000 DH** pour l'ancien seuil (0,30) et **459 500 DH** pour le seuil du meilleur F1 (0,35).

## Ce qui compte pour le modèle
Globalement, les variables classées par importance décroissante (coefficients standardisés sur le logit / baisse d'average precision par permutation) sont :
1. `vibration_mm_s` : +2,164 (permutation : 0,519)
2. `temperature_c` : +1,370 (permutation : 0,171)
3. `load_pct` : +1,248 (permutation : 0,162)
4. `runtime_hours` : +0,718 (permutation : 0,055)

Localement, la route `POST /v1/explain` calcule les valeurs SHAP exactes sur l'échelle du logit (`base + somme des contributions = logit`), permettant au chef d'équipe de voir quelles mesures poussent une machine vers l'alerte.

## Limites
- **Données synthétiques** : le modèle n'a pas encore été entraîné sur des historiques réels de l'atelier ; ses performances réelles devront être revalidées dès que des données terrain seront disponibles.
- **Variables absentes** : le modèle ignore le type de machine, l'historique des maintenances récentes, la qualité des pièces ou la température ambiante.
- **Hors domaine & linéarité** : une régression logistique suppose une relation linéaire sur le logit et peut extrapoler de manière peu fiable hors des plages d'entraînement (ou en cas de capteur défaillant).
- **Explication ≠ causalité** : les contributions de `/v1/explain` expliquent le calcul du modèle, pas la cause physique exacte d'une panne.

## Usage prévu
- **Usage prévu** : outil d'aide à la priorisation des inspections préventives en atelier par des techniciens de maintenance.
- **Usages exclus** : arrêt automatique sans supervision humaine, mise en sécurité critique de personnes ou décision contractuelle/juridique sans contrôle technique.
