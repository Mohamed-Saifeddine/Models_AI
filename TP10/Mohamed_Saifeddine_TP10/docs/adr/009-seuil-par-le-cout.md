# ADR 009 : Choisir le seuil d'alerte par le coût

Date : 30/12/2026 · Auteurs : Mohamed Saifeddine, Sara Hajdaoui, Ilyas Edhoum, Marwa Khabarate

## Contexte
Le chef d'atelier constate encore trop de pannes imprévues avec l'ancien seuil par défaut (0,30). Une panne ratée (faux négatif) coûte **10 000 DH** à l'atelier, tandis qu'une fausse alerte (faux positif) coûte **1 500 DH**. Le choix du seuil doit minimiser le coût total pour l'atelier plutôt que de traiter les deux erreurs de façon symétrique.

## Options étudiées
1. **Seuil 0,30 (ancien choix)** :
   - Rappel = 0,750 (34 pannes ratées sur 136), Précision = 0,622 (62 fausses alertes), F1 = 0,680.
   - Coût sur 1 000 relevés : **433 000 DH**.
   - Inconvénient : trop de pannes coûteuses passent entre les mailles.
2. **Seuil 0,35 (meilleur F1 = 0,683)** :
   - Rappel = 0,721 (38 pannes ratées), Précision = 0,649 (53 fausses alertes).
   - Coût sur 1 000 relevés : **459 500 DH**.
   - Inconvénient : le F1 suppose qu'un faux négatif et un faux positif coûtent pareil, ce qui renchérit la facture.
3. **Seuil 0,15 (seuil de coût minimal mesuré, proche du seuil théorique 0,130)** :
   - Rappel = 0,875 (17 pannes ratées seulement), Précision = 0,500 (119 fausses alertes), F1 = 0,636.
   - Coût sur 1 000 relevés : **348 500 DH**.
   - Avantage : économie de **84 500 DH** par 1 000 relevés par rapport à 0,30 (et 111 000 DH par rapport au meilleur F1).

## Décision
Nous retenons le seuil **`0,15`** comme valeur par défaut (`MAINTAI_THRESHOLD=0.15` dans `maintai/config.py`), car c'est le seuil qui minimise le coût total sur le jeu de test (348 500 DH) tout en maintenant un rappel ≥ 0,85 et une précision ≥ 0,45.

## Conséquences
- **Pour l'atelier** : le nombre de pannes ratées est divisé par deux (17 au lieu de 34 sur 1 000 relevés), mais le volume d'alertes à vérifier augmente (238 alertes au lieu de 164, dont environ une sur deux est une fausse alerte).
- **Maintenance & suivi** : ce seuil devient un garde-fou dans la CI (`test_qualite_minimale_au_seuil_choisi`). Si le coût d'une panne ou d'une inspection évolue, il faudra relancer `python -m maintai.evaluation` et réviser cette décision.
