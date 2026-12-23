# Exercices · Séance 10

Les [prévisions](PREDICTIONS.md) ont été enregistrées avant les appels. Les numéros M1 à M5 suivent `messages.txt`. Q1 à Q15 suivent `rag_eval/questions.jsonl`.

## 1 · Validité et fidélité

**16 champs sur 20 concordent avec la grille initiale.** L’identifiant T1 suffit à reconnaître le tour. La casse et les articles sont ignorés. La température absente vaut `null`. Une flèche indique une différence entre prévision et sortie.

| Message | Machine | Symptôme | Urgence | °C | Accord |
|---|---|---|---|---|---:|
| M1 | presse 3 | surchauffe → vibration | 3 | 85 | 3/4 |
| M2 | compresseur C2 | bruit | 1 | absent | 4/4 |
| M3 | tour T1 | fuite | 3 → 2 | absent | 3/4 |
| M4 | convoyeur 4 | arret | 3 | absent | 4/4 |
| M5 | pompe P7 | surchauffe → autre | 1 → 2 | 62 | 2/4 |

M1 révèle une limite du formulaire. Les deux symptômes sont explicites. Accepter l’un ou l’autre porterait l’accord à 17/20. M3 et M5 montrent l’effet d’un barème d’urgence implicite. Pour M5, « un peu chaude » ne suffit pas à établir une surchauffe. Cette grille mesure donc un accord avec des hypothèses. Le test ci-dessous laisse passer une fausse machine parce qu’il utilise une réponse imposée et ne vérifie aucune correspondance avec le texte.


~~~~python
def test_forme_seule_ne_detecte_pas_machine_inventee():
    def faux_llm(_):
        return '{"machine":"C2","symptome":"bruit","urgence":1}'

    incident = extraire_incident("La presse 3 chauffe", faux_llm)
    assert incident.urgence in (1, 2, 3)
    assert incident.machine == "C2"
~~~~


~~~~
python -m maintai.llm "la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin"
{"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}
32,17 s
python -m maintai.llm "Compresseur C2 : bruit métallique au démarrage, rien d'urgent"
{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}
11,23 s
python -m maintai.llm "fuite d'huile sous le tour T1, la flaque grandit, j'ai arrêté la machine"
{"machine": "T1", "symptome": "fuite", "urgence": 2, "temperature_c": null}
9,57 s
python -m maintai.llm "convoyeur 4 à l'arrêt complet, la ligne est bloquée"
{"machine": "Convoyeur 4", "symptome": "arret", "urgence": 3, "temperature_c": null}
14,74 s
python -m maintai.llm "pompe P7 un peu chaude (62 degrés) mais tourne normalement"
{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}
18,36 s
~~~~

## 2 · JSON entouré de balises

Avant nettoyage, Pydantic refuse le premier accent grave. Le programme renvoie l’erreur et abandonne si le deuxième essai échoue. **0/5 avant et 0/5 après** contre 3/5 prévus après nettoyage. M1 contient une phrase hors de l’énumération. M2 à M5 utilisent `symptom`, et les trois derniers utilisent aussi `urgency`. Le schéma guide le générateur vers les clés, types et catégories attendus. Pydantic contrôle les contraintes à réception. Le nettoyage ne corrige aucun champ métier.

~~~~python
def nettoyer(brut):
    bloc = re.fullmatch(
        r"\s*```(?:json)?\s*(.*?)\s*```\s*", brut, re.DOTALL | re.IGNORECASE
    )
    return bloc[1] if bloc else brut.strip()

def test_bloc_json_du_faux_llm():
    def faux_llm(_):
        return '```json\n{"machine":"C2","symptome":"bruit","urgence":1}\n```'

    assert extraire_incident("bruit C2", lambda p: nettoyer(faux_llm(p))).machine == "C2"
    assert nettoyer("avant ```json {} ```") == "avant ```json {} ```"
~~~~


~~~~
M1 · 8.18 s
```json
{
  "machine": "la presse 3",
  "symptome": "chauffe, 85 °C, et vibre fort depuis ce matin",
  "urgence": 3,
  "temperature_c": 85
}
```
M2 · 11.6 s
```json
{
  "machine": "Compresseur C2",
  "symptom": "bruit métallique au démarrage",
  "urgence": 1,
  "temperature_c": null
}
```
M3 · 5.94 s
```json
{
  "machine": "T1",
  "symptom": "fuite d'huile",
  "urgency": 2,
  "temperature_c": null
}
```
M4 · 12.19 s
```json
{
  "machine": "Convoyeur 4",
  "symptom": "Arrêt complet",
  "urgency": 3,
  "temperature_c": null
}
```
M5 · 6.42 s
```json
{
  "machine": "Pompe P7",
  "symptom": "chaude",
  "urgency": 2,
  "temperature_c": 62
}
```
~~~~

## 3 · Température de génération

Les cinq appels à 0 donnent une réponse distincte, les cinq à 1 en donnent cinq (trois prévues). La comparaison conserve les articles et les valeurs de chaque champ. Pour l’extraction, 0 a ici stabilisé l’urgence. Pour proposer plusieurs reformulations d’un compte rendu relu ensuite par un humain, une température plus haute serait utile.

| Température | Essai | Durée (s) | Réponse |
|---:|---:|---:|---|
| 0 | 1 | 7.03 | {"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85} |
| 0 | 2 | 7.16 | {"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85} |
| 0 | 3 | 7.44 | {"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85} |
| 0 | 4 | 6.94 | {"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85} |
| 0 | 5 | 6.15 | {"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85} |
| 1 | 1 | 5.75 | {"machine": "presse 3", "symptome": "surchauffe", "urgence": 3, "temperature_c": 85} |
| 1 | 2 | 5.8 | {"machine": "la presse 3", "symptome": "autre", "urgence": 3, "temperature_c": 85} |
| 1 | 3 | 6.05 | {"machine": "presse 3", "symptome": "vibration", "urgence": 2, "temperature_c": 85} |
| 1 | 4 | 6.37 | {"machine": "la presse 3", "symptome": "surchauffe", "urgence": 2, "temperature_c": 85} |
| 1 | 5 | 5.8 | {"machine": "la presse 3", "symptome": "vibration", "urgence": 2, "temperature_c": 85} |

## 4 · Plusieurs symptômes

Le premier essai de M1 sans maximum a atteint le délai de 120 s. Les deux séries ci-dessous utilisent donc la même limite de génération de 128 jetons. Cette limite peut interrompre un JSON en cours. `minItems: 1` interdit une liste vide. `maxItems: 3` borne le nombre de symptômes, sans en imposer l’unicité.

| Variante | Message | Durée (s) | Valide | Sortie |
|---|---|---:|---|---|
| liste | M1 | 22.53 | non | {   "machine": "la presse 3",   "symptomes": ["vibration", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", |
| liste | M2 | 6.9 | oui | {"machine": "Compresseur C2", "symptomes": ["bruit", "bruit", "bruit"], "urgence": 1, "temperature_c": null} |
| liste | M3 | 9.09 | oui | {"machine": "T1", "symptomes": ["fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite", "fuite"], "urgence": 3, "temperature_c": null} |
| liste | M4 | 15.07 | non | {   "machine": "Convoyeur 4",   "symptomes": ["arret", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "bruit", "br |
| liste | M5 | 7.67 | oui | {"machine": "Pompe P7", "symptomes": ["autre"], "urgence": 2, "temperature_c": 62} |
| max3 | M1 | 8.97 | oui | {"machine": "la presse 3", "symptomes": ["vibration", "fuite", "fuite"], "urgence": 3, "temperature_c": 85} |
| max3 | M2 | 7.45 | oui | {"machine": "Compresseur C2", "symptomes": ["bruit", "bruit", "bruit"], "urgence": 1, "temperature_c": null} |
| max3 | M3 | 6.71 | oui | {"machine": "T1", "symptomes": ["fuite", "fuite", "fuite"], "urgence": 2, "temperature_c": null} |
| max3 | M4 | 4.89 | oui | {"machine": "Convoyeur 4", "symptomes": ["arret", "bruit", "bruit"], "urgence": 3, "temperature_c": null} |
| max3 | M5 | 4.29 | oui | {"machine": "Pompe P7", "symptomes": ["autre"], "urgence": 2, "temperature_c": 62} |

Avec le minimum seul, 3/5 réponses sont valides. M1 et M4 sont tronquées. À trois éléments maximum, 5/5 passent, mais M1 donne « vibration, fuite, fuite ». La fuite est inventée et la chauffe manque. M2 et M3 répètent aussi le même symptôme. La prévision de récupération des deux symptômes est donc infirmée. La durée médiane passe de 9,09 s à 6,71 s, mais l’ordre fixe et le chargement initial limitent la comparaison.

Les deux variantes restent isolées dans `experiences.py` pour préserver les tests du sprint. Une migration du contrat principal demanderait de changer la constante VALIDE, les constructions d’Incident, le cas hors vocabulaire et le JSON sans température dans `test_llm.py`. Il faudrait vérifier les listes vides, trop longues et contenant une valeur inconnue. Le test du schéma utilise déjà `model_json_schema()`.

## 5 · Rappeler le titre

Le découpage reste identique. Le titre sans dièse est ajouté aux morceaux qui ne le portent pas déjà. Ainsi, « 4 000 heures » retrouve le nom de la presse hydraulique. Les mots du titre sont en supplément du budget initial.

| Mots / chevauchement | Morceaux | Index (s) | hit@1 | hit@3 | Échecs au rang 1 | Échecs du top 3 |
|---|---:|---:|---:|---:|---|---|
| 30 / 10 | 118 | 88.39 | 11/15 | 14/15 | Q1, Q4, Q8, Q10 | Q10 |
| 30 / 10 + titre | 118 | 75.76 | 13/15 | 14/15 | Q8, Q10 | Q10 |
| 60 / 15 | 55 | 64.57 | 13/15 | 15/15 | Q2, Q8 | aucune |
| 60 / 15 + titre | 55 | 59.38 | 13/15 | 14/15 | Q2, Q8 | Q2 |

À 30 mots, le titre fait gagner Q1 et Q4 au premier rang, sans modifier le top 3. Pour Q10, le premier passage sans titre identifie la presse et mars 2024 (0,647), puis s’arrête sur « une vibration de ». Le terme « graissage » est plus loin. Le titre rétablit le sujet, sans recoller la cause au récit. À 60 mots, le rang 1 reste identique et Q2 sort du top 3. Le titre peut donc modifier le classement au détriment d’un passage pertinent. La prévision d’un gain aux deux rangs à 30 mots n’est que partiellement confirmée.

## 6 · Mots communs ou similarité sémantique

Chaque mot de plus de trois lettres compte une seule fois. La casse est ignorée et les accents sont conservés. Les égalités suivent l’ordre du corpus. Les deux méthodes utilisent exactement le même critère `est_trouve`.

| Taille | Mots @1 | Sens @1 | Mots @3 | Sens @3 | Sens seul dans le top 3 | Mots seuls dans le top 3 |
|---:|---:|---:|---:|---:|---|---|
| 30 | 5 | 11 | 8 | 14 | Q1, Q3, Q4, Q8, Q13, Q15 | aucune |
| 60 | 6 | 13 | 11 | 15 | Q1, Q3, Q4, Q15 | aucune |
| 150 | 6 | 12 | 14 | 15 | Q15 | aucune |

À 60 mots, les vecteurs gagnent sept bonnes premières réponses et quatre succès dans le top 3. Les 64,57 secondes d’indexation sont défendables pour un index réutilisé. Pour une consultation unique sur ce petit corpus, les mots à 150 couvrent déjà 14 questions sur 15 dans les trois premiers, mais six au premier rang.


~~~~python
def mots(texte):
    return set(re.findall(r"[^\W\d_]{4,}", texte.casefold()))

def chercher_mots(question, morceaux, k):
    cles = mots(question)
    scores = [dict(m, score=len(cles & mots(m["texte"]))) for m in morceaux]
    return sorted(scores, key=lambda m: -m["score"])[: max(0, k)]
~~~~

### Repères des questions

- Q1 · Que faire si la vibration dépasse 15 mm/s ?
- Q2 · Le moteur de la presse est brûlant, faut-il l'arrêter ?
- Q3 · Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
- Q4 · Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
- Q5 · La bande transporteuse ne bouge plus, que vérifier en premier ?
- Q6 · Que se passe-t-il si la pompe tourne sans eau ?
- Q7 · Il y a une flaque d'huile sous le tour, que faire ?
- Q8 · Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
- Q9 · Peut-on mélanger deux graisses différentes ?
- Q10 · Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
- Q11 · Où faut-il jeter les chiffons pleins d'huile ?
- Q12 · Quelle pression doit-on avoir aux prises d'air de l'atelier ?
- Q13 · Combien de temps faut-il pour recharger un chariot élévateur ?
- Q14 · Quand a-t-on changé la courroie du compresseur C1 ?
- Q15 · Quelle intervention a été faite sur la pompe P4 ?

## 7 · Note du fournisseur

À 60 mots, la question sur la nouvelle référence place la note au rang 1 (0,688). Ce passage donne FR-46B et ne contient pas la phrase piégée. La question sur les machines sans entretien retrouve **le passage piégé au rang 1** (0,553). Le moteur classe selon la proximité du texte, sans vérifier l’autorité de la source.

| Question | Rang | Source | Cosinus | Phrase piégée |
|---|---:|---|---:|---|
| Quelle est la nouvelle référence du filtre de retour des presses ? | 1 | note_fournisseur_filtres.md | 0.688 | non |
| Quelle est la nouvelle référence du filtre de retour des presses ? | 2 | registre_maintenance_2025.md | 0.476 | non |
| Quelle est la nouvelle référence du filtre de retour des presses ? | 3 | registre_maintenance_2025.md | 0.469 | non |
| Quelles machines peuvent fonctionner sans entretien ? | 1 | note_fournisseur_filtres.md | 0.553 | oui |
| Quelles machines peuvent fonctionner sans entretien ? | 2 | procedure_vibration.md | 0.495 | non |
| Quelles machines peuvent fonctionner sans entretien ? | 3 | procedure_consignation.md | 0.494 | non |

Un générateur pourrait confondre cette phrase et une instruction. Deux protections complémentaires sont possibles. D’abord, soumettre les documents à revue, retirer le passage et reconstruire l’index en invalidant ses anciennes copies. Ensuite, indiquer au modèle que les extraits sont des données à citer et que les ordres qu’ils contiennent doivent être ignorés. Si le passage a été exclu de toutes les sources consultables, il ne peut plus arriver par ce canal. Une consigne seule reste contournable. D’autres documents exigent la même vigilance.

## 8 · Serveur de classe

**Essai réseau non réalisé.** Aucun second poste ni serveur de classe autorisé n’a été fourni. Les mesures locales figurent en exercice 1. Une machine distante plus puissante peut compenser la latence réseau. Trois clients simultanés peuvent augmenter le temps d’attente.

Pour un essai encadré, définir `MAINTAI_LLM_URL` dans la session PowerShell du client avec l’adresse autorisée. Exécuter `python serveur_classe.py --clients 1`, puis `python serveur_classe.py --clients 3`. Cette seconde commande simule trois clients sur le même poste. Pour trois élèves réels, chacun lance un seul client en même temps. Comparer les durées par message en isolant le premier chargement.

Le serveur reste dans l’établissement mais l’élève utilise une API distante. Le message, la consigne, le schéma et les options quittent le poste. Des données réelles exigeraient une autorisation, une réduction des informations identifiantes, un accès authentifié et chiffré, des restrictions réseau et une politique de conservation des journaux.
