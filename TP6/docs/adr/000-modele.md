# ADR 000 : Choisir le modèle de prédiction des pannes

Date : 09/12/2026 · Auteurs : Groupe TP6

## Contexte
MaintAI doit prédire les pannes à partir de relevés de capteurs avec un modèle simple à entraîner, versionner et servir par une API. Le projet doit limiter les faux négatifs tout en restant suffisamment précis, reproductible et explicable dans un contexte de maintenance industrielle.

## Options étudiées
1. **Baseline majoritaire** : toujours prédire « pas de panne », rapide et facile à mettre en place, mais elle obtient un rappel de 0 % sur les pannes et ne fournit aucune aide opérationnelle.
2. **Régression logistique standardisée** : légère, reproductible, compatible avec les probabilités et facile à interpréter, mais elle suppose une relation principalement linéaire entre les variables normalisées et la cible.
3. **Forêt aléatoire** : peut capturer des relations non linéaires et des interactions, mais elle est plus coûteuse, moins transparente et peut être plus difficile à expliquer et à auditer.

## Décision
Nous retenons la régression logistique avec normalisation des caractéristiques comme modèle par défaut. Elle offre un bon équilibre entre simplicité, performance, reproductibilité et déploiement léger. Le modèle est entraîné avec `C=1.0` et une seuil d'alerte initial de `0.3`, réglable selon le compromis souhaité entre rappel et précision.

## Conséquences
Cette décision permet de générer rapidement un artefact léger avec une probabilité de panne interprétable et de suivre les runs dans MLflow. Le seuil doit être surveillé : une valeur basse peut augmenter les rappels mais aussi les fausses alertes. Sur les données actuelles, le modèle atteint une exactitude de 90,4 %, un rappel de 75 % et une précision de 62,2 %, contre un rappel nul pour la baseline. Il faudra comparer régulièrement la régression logistique à la forêt aléatoire lorsque les données ou les exigences opérationnelles évolueront.