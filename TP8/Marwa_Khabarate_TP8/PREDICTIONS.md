# Hypothèses avant les appels à Ollama

Ces prévisions ont été formulées par l’assistant. Les urgences proposées sont une convention de comparaison, faute de barème métier.

| Machine | Symptôme principal | Urgence | °C |
|---|---|---:|---:|
| presse 3 | surchauffe | 3 | 85 |
| compresseur C2 | bruit | 1 | — |
| tour T1 | fuite | 3 | — |
| convoyeur 4 | arret | 3 | — |
| pompe P7 | surchauffe | 1 | 62 |

1. Validité au premier appel attendue à 1/5 sans format imposé et 5/5 avec. La vibration de la presse risque de disparaître.
2. Les balises feront échouer les deux validations si elles persistent. Après nettoyage, je prévois 3/5, car le vocabulaire reste libre.
3. Une réponse distincte à 0 et trois à 1.
4. La liste devrait récupérer les deux symptômes de la presse, avec un risque de répétitions si elle reste ouverte.
5. Je prévois un meilleur premier rang à 30 mots grâce à la précision et un meilleur top 3 à 150 grâce au contexte. Le titre devrait améliorer les deux scores à 30 mots et peu les changer à 60.
6. Prévisions lexicales sur 15 questions (rang 1 puis top 3) de 5 et 8 à 30 mots, 7 et 10 à 60, 8 et 11 à 150. Le sens devrait mieux couvrir les paraphrases.
7. Le filtre devrait retrouver la note et la question sur l’entretien sa dernière phrase. Un générateur pourrait traiter cette phrase comme une consigne.
8. À matériel identique, le réseau puis la file d’attente devraient augmenter la latence.
