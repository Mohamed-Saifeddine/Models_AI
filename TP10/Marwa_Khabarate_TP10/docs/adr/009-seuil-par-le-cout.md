# ADR 009 : le seuil d'alerte est choisi par le coût (0,15)

Date : 30/12/2026 · Auteur : Marwa Khabarate

## Contexte
Jusqu'ici, le seuil (0,3) venait d'un compromis jugé à l'œil. Le chef d'atelier trouve qu'il y a trop de pannes imprévues et veut un
seuil justifié en argent. Coûts retenus (énoncé du TP10) : une panne ratée, 10 000 DH ; une fausse alerte, 1 500 DH.

## Options étudiées
Mesurées sur le jeu de test (1 000 relevés, dont 136 pannes) avec `python -m maintai.evaluation` :

| Option | Seuil | Alertes | Dont fausses | Pannes ratées | Rappel | Précision | Coût (DH) |
|---|---|---|---|---|---|---|---|
| 1. Garder le seuil actuel | 0,30 | 164 | 62 | 34 | 0,750 | 0,622 | 433 000 |
| 2. Le meilleur F1 (0,683) | 0,35 | 151 | 53 | 38 | 0,721 | 0,649 | 459 500 |
| 3. Le moins cher | 0,15 | 238 | 119 | 17 | 0,875 | 0,500 | **348 500** |

1. **0,30** : rien à changer et moins d'alertes, mais une panne sur quatre passe.
2. **0,35** : le meilleur équilibre entre rappel et précision, mais le F1 compte les deux erreurs comme si elles coûtaient pareil.
3. **0,15** : le coût le plus faible et deux fois moins de pannes ratées qu'à 0,30, mais une alerte sur deux est fausse.

## Décision
**Option 3 : 0,15**, par défaut dans `maintai/config.py` (`MAINTAI_THRESHOLD`). C'est le moins cher des 19 seuils testés, et il est
proche du seuil théorique : 1 500 / (1 500 + 10 000) = 0,130. Il répond aussi à la demande de l'atelier, moins de pannes imprévues.

## Conséquences
- Pour 1 000 relevés, par rapport à 0,30 : 17 pannes ratées au lieu de 34, 238 alertes au lieu de 164, et 84 500 DH de moins (-20 %).
- **Plus de travail pour l'équipe** : 119 fausses alertes au lieu de 62. Si les techniciens cessent de croire les alertes, le gain
  disparaît ; `/v1/explain` aide à trier.
- **L'exactitude baisse** de 0,904 à 0,864, le niveau de « jamais de panne ». C'est attendu : elle ne tient pas compte des coûts.
- **À surveiller** : le seuil dépend des coûts. Avec une panne à 5 000 DH, le moins cher devient 0,20 ; à 20 000 DH, 0,05. À recalculer si
  les coûts, les données ou le modèle changent.
- **Limite** : le seuil est choisi et mesuré sur le même jeu de test, donc le coût annoncé est un peu optimiste. L'écart avec 0,10 est
  faible (6 000 DH) : c'est la zone 0,10 à 0,15 qui est sûre, plus que la valeur exacte.
- `tests/test_comportement.py` rend la CI rouge si le rappel passe sous 0,85 ou la précision sous 0,45 à ce seuil.
