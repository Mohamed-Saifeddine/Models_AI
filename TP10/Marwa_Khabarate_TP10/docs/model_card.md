# Fiche du modèle : MaintAI, prédiction de panne

Version : 1.0.0 · Date : 30/12/2026 · Équipe : Sara Hajdaoui, Ilyass Edhoum, Mohamed Saifeddine, Marwa Khabarate

## Ce que fait le modèle
Le modèle reçoit un relevé de quatre capteurs d'une machine et rend une probabilité de panne, entre 0 et 1. Si elle atteint le seuil,
MaintAI affiche une alerte. Le modèle n'arrête rien : c'est le chef d'équipe qui décide de la suite. C'est une régression logistique
(C = 1,0) sur des variables standardisées.

## Données
Les données sont **synthétiques** : `python -m maintai.dataset` les génère avec une règle écrite à la main et du bruit (graine 42).

- 5 000 relevés, dont 678 pannes (13,6 %).
- Cible : `failure`, 1 pour une panne, 0 sinon.
- Découpage stratifié : 4 000 relevés pour l'entraînement, 1 000 pour le test (dont 136 pannes).

| Variable | Unité | Plage dans les données |
|---|---|---|
| `temperature_c` | °C | 23,5 à 94,5 |
| `vibration_mm_s` | mm/s | 0,02 à 22,23 |
| `load_pct` | % de la charge nominale | 20 à 100 |
| `runtime_hours` | heures cumulées | 3 à 20 000 |

## Performances
Sur les 1 000 relevés du jeu de test, au seuil 0,15 :

| | MaintAI | « Jamais de panne » |
|---|---|---|
| Rappel | 0,875 (119 pannes vues sur 136) | 0 |
| Précision | 0,500 (119 vraies alertes sur 238) | sans objet (aucune alerte) |
| F1 | 0,636 | 0 |
| Exactitude | 0,864 | 0,864 |
| Coût | 348 500 DH | 1 360 000 DH |

L'exactitude est la même : elle ne permet pas de juger ce modèle, car la panne est rare. Mesures sans seuil : AUC 0,944,
précision moyenne (AP) 0,760.

## Seuil d'alerte
Seuil utilisé : 0,15

C'est le moins cher des 19 seuils testés, avec une panne ratée à 10 000 DH et une fausse alerte à 1 500 DH
([ADR 009](adr/009-seuil-par-le-cout.md)). Pour 1 000 relevés, il coûte 348 500 DH, contre 433 000 DH avec l'ancien seuil de 0,30 : 17
pannes ratées au lieu de 34, mais 119 fausses alertes au lieu de 62. Si les coûts changent, le seuil doit être recalculé.

## Ce qui compte pour le modèle
| Variable | Coefficient (effet d'un écart-type sur le logit) | Permutation (baisse de l'AP) |
|---|---|---|
| `vibration_mm_s` | 2,164 | 0,519 |
| `temperature_c` | 1,370 | 0,171 |
| `load_pct` | 1,248 | 0,162 |
| `runtime_hours` | 0,718 | 0,055 |

Les deux méthodes donnent le même ordre. Pour une alerte précise, `POST /v1/explain` donne ce que chaque variable ajoute ou retire au
logit, de la plus forte à la plus faible. Cela décrit le calcul du modèle, pas la cause physique de la panne.

## Limites
- **Données synthétiques** : ces performances ne disent rien d'un vrai atelier. Il faut réentraîner et remesurer sur des relevés réels.
- **Une alerte sur deux est fausse**, et 17 pannes sur 136 passent quand même.
- **Variables absentes** : l'âge des pièces, le type de machine, la dernière maintenance, le bruit, la pression d'huile.
- **Un relevé isolé** : le modèle ne voit pas l'évolution dans le temps, par exemple une vibration qui monte depuis trois jours.
- **Hors des plages d'entraînement** : l'API accepte jusqu'à 150 °C et 100 000 h, mais le modèle n'a rien vu au-delà de 94,5 °C et
  20 000 h. Sa réponse y est une extrapolation.
- **Seuil choisi sur le jeu de test** : le coût annoncé est un peu optimiste.

## Usage prévu
Aider un chef d'équipe à choisir les machines à inspecter en premier. Le modèle ne doit pas servir à arrêter une machine
automatiquement, à annuler une maintenance prévue, à garantir la sécurité d'une personne, ni à évaluer le travail d'un technicien.
