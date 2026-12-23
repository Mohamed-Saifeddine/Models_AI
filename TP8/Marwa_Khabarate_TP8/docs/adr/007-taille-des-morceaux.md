# ADR 007 · Taille des morceaux de MaintAI

**23 décembre 2026 · Décision locale pour la séance 11**

## Contexte

Le générateur recevra trois passages issus de notices, de procédures et de rapports. Il faut conserver ensemble la machine, la situation et la réponse sans remplir le contexte d’informations inutiles.

## Options étudiées

Les quinze questions ont été évaluées avec `bge-m3:567m`, sans préfixe de titre. Chaque succès exige le bon document et la présence de la réponse. Les durées incluent la sauvegarde, par lots de douze.

| Mots | Chevauchement | Passages | Index (s) | Rang 1 | Top 3 | Budget de 3 passages |
|---:|---:|---:|---:|---:|---:|---:|
| 30 | 10 | 118 | 88,39 | 11/15 | 14/15 | 90 mots |
| 60 | 15 | 55 | 64,57 | 13/15 | 15/15 | 180 mots |
| 150 | 30 | 22 | 48,38 | 12/15 | 15/15 | 450 mots |

## Décision

Retenir **60 mots et 15 mots de chevauchement** pour l’index standard. Le pas de 45 mots limite les coupures au milieu d’une explication. La question sur la panne de mars 2024 échoue à 30 mots et réussit dès le premier rang à 60. Passer à 150 réduit le temps d’indexation, sans gain de couverture à trois.

## Conséquences

À chaque question, trois passages de 60 mots représentent au maximum 180 mots, soit 270 de moins qu’avec 150. Ce plafond exclut la consigne, les sources et la question. Le nombre de jetons doit être mesuré séparément. Des extraits voisins peuvent répéter une partie de la réponse.

Conserver les références de source et vérifier le classement des procédures face aux rapports historiques. Avant de changer d’encodeur, reconstruire tout l’index et rejouer les quinze questions, puis élargir le jeu avec des formulations inédites et des questions sans réponse. Les variantes avec titre sont comparées dans [les exercices](../../EXERCICES.md).
