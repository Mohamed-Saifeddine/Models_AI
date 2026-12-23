# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe** G1 · **Membre** Mohamed Saifeddine · **Date** 23/12/2026

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                    ID              SIZE      MODIFIED
qwen2.5:1.5b            65ec06548149    986 MB    54 seconds ago
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    55 seconds ago
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
================== 16 failed, 57 passed, 4 warnings in 31.07s ==================
```

## 2. Sprint 1 · Du message du technicien à un incident vérifié

**Hypothèse de travail consignée avant les essais.** Sur cinq messages, 2 réponses valides sur 5 sans schéma imposé et 5 sur 5 avec le schéma.

### Classe et fonction

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande au LLM de remplir le formulaire ; vérifie ; renvoie l'erreur une fois ; abandonne."""
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    for tentative in range(2):
        reponse = llm(consigne)
        try:
            return Incident.model_validate_json(reponse)
        except ValidationError as erreur:
            if tentative == 1:
                raise ValueError("Le LLM n'a pas produit de JSON valide") from erreur
            consigne += f"\n\nRéponse invalide : {erreur.errors()[0]['msg']}. Réessaie."
```

Sortie du terminal après le sprint 1.

```text
$ .venv/bin/python -m pytest tests/test_llm.py -q
..........                                                               [100%]
10 passed in 0.07s
```

### Essais avec Ollama

Pour chaque message, la même consigne a été envoyée à `qwen2.5:1.5b` avec et sans le schéma d'`Incident`. La validité est celle de la première réponse brute. La durée inclut le second essai lorsqu'il a fallu relancer le modèle.

| Message | Sans schéma | Durée sans schéma | Avec schéma | Durée avec schéma |
|---|---|---:|---|---:|
| Presse 3 | Refusée | 2,37 s | Valide | 0,36 s |
| Compresseur C2 | Refusée | 0,68 s | Valide | 0,26 s |
| Tour T1 | Refusée | 0,60 s | Valide | 0,24 s |
| Convoyeur 4 | Refusée | 0,59 s | Valide | 0,29 s |
| Pompe P7 | Refusée | 0,62 s | Valide | 0,29 s |

**Bilan mesuré** · 0/5 sans schéma au premier essai et après la relance, 5/5 avec schéma dès le premier essai. Sans schéma, le modèle a entouré ses réponses de balises Markdown et a parfois utilisé des champs comme `symptom` et `urgency`.

Deux exécutions chronométrées de la commande :

```text
$ time .venv/bin/python -m maintai.llm "la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin"
{"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}
.venv/bin/python -m maintai.llm   0.10s user 0.04s system 24% cpu 0.575 total

$ time .venv/bin/python -m maintai.llm "Compresseur C2 : bruit métallique au démarrage, rien d'urgent"
{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}
.venv/bin/python -m maintai.llm   0.09s user 0.02s system 27% cpu 0.425 total
```

### Un incident valide mais faux

> La pompe P7 fait du bruit sans surchauffe. C'est le moteur voisin V2 qui est à 90 °C, et la température de la pompe est inconnue.

```json
{"machine": "P7", "symptome": "bruit", "urgence": 2, "temperature_c": 90.0}
```

Pydantic accepte `90.0`, qui est dans l'intervalle autorisé. Dans le message, cette température appartient au moteur V2. La température de la pompe P7 est inconnue et devrait être `null`.

## 3. Sprint 2 · Chercher par le sens

**Hypothèse de travail consignée avant les mesures.** Les morceaux de 30 mots devraient mieux cibler le premier résultat et donner le meilleur hit@1. Les morceaux de 150 mots devraient conserver davantage de contexte et donner le meilleur hit@3.

### Découpage et recherche

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    morceaux = []
    for debut in range(0, len(mots), taille - chevauchement):
        fin = debut + taille
        morceaux.append(" ".join(mots[debut:fin]))
        if fin >= len(mots):
            break
    return morceaux


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    if k <= 0:
        return []

    vecteur_question = normaliser(embed([question]))[0]
    scores = index.vecteurs @ vecteur_question
    positions = np.argsort(-scores, kind="stable")[:k]
    return [
        {**index.morceaux[position], "score": round(float(scores[position]), 3)}
        for position in positions
    ]
```

Sortie du terminal pour la suite complète.

```text
$ .venv/bin/python -m pytest -q --disable-warnings
........................................................................ [ 98%]
.                                                                        [100%]
73 passed, 4 warnings in 8.04s
```

### Index de référence

L'index par défaut à 60 mots et 15 mots de chevauchement produit 55 morceaux. Les scores sont de 8/15 au premier résultat et de 13/15 dans les trois premiers. Voici le top 3 pour « Que faire si la vibration dépasse 15 mm/s ? ».

```text
0.670  procedure_vibration.md           # Procédure : vibration anormale Cette procédure s'applique à toutes l...
0.637  procedure_vibration.md           et 15 mm/s, la machine reste en service mais une inspection est progra...
0.582  procedure_vibration.md           dans le registre de maintenance. La remise en service n'est autorisée ...
```

### Comparaison des deux tailles

```text
$ python -m maintai.rag.index --taille 30 --chevauchement 10
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 2 s
$ python -m maintai.rag.evaluate -k 1
hit@1 = 0.53 (8/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
  ratée : Combien de temps faut-il pour recharger un chariot élévateur ?
$ python -m maintai.rag.evaluate -k 3
hit@3 = 0.80 (12/15 questions)
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
```

```text
$ python -m maintai.rag.index --taille 150 --chevauchement 30
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 1 s
$ python -m maintai.rag.evaluate -k 1
hit@1 = 0.67 (10/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : Que se passe-t-il si la pompe tourne sans eau ?
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
$ python -m maintai.rag.evaluate -k 3
hit@3 = 0.87 (13/15 questions)
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
```

| Taille et chevauchement | Morceaux | Durée affichée de l'indexation | hit@1 | hit@3 |
|---|---:|---:|---:|---:|
| 30 mots et 10 mots | 118 | 2 s | 0,53 (8/15) | 0,80 (12/15) |
| 150 mots et 30 mots | 22 | 1 s | 0,67 (10/15) | 0,87 (13/15) |

Les morceaux de 150 mots arrivent en tête sur les deux métriques. L'hypothèse sur le hit@1 des morceaux courts est infirmée sur ces quinze questions. Les durées sont indicatives et arrondies à la seconde par la commande.

### Une question ratée

« Quand a-t-on changé la courroie du compresseur C1 ? » attend la date **14 avril** dans `registre_maintenance_2025.md`. Avec l'index 150/30, le premier résultat a un score de 0,573 et vient du bon registre, mais il commence par « d'entraînement, détendue et fissurée » et enchaîne sur l'intervention du 2 mai. Le passage commence après la date attendue. Les deux suivants viennent du rapport sur le compresseur C2 et de la notice des compresseurs C1/C2.

```text
0.573  registre_maintenance_2025.md     d'entraînement, détendue et fissurée ; bruit au démarrage disparu. - 2...
0.550  rapport_incident_2024_07.md      # Rapport d'incident : compresseur C2, juillet 2024 ## Faits Pendant l...
0.542  notice_compresseur.md            # Notice : compresseur à vis CV-37 (compresseurs C1 et C2) ## Descript...
```

## 4. Décision · ADR 007

Pour la séance 11, le choix retenu est **150 mots avec un chevauchement de 30 mots**. Cette configuration a donné 10 réponses sur 15 au premier rang et 13 sur 15 dans les trois premiers. L'[ADR 007](docs/adr/007-taille-des-morceaux.md) détaille le coût en contexte pour le LLM et le cas de la date manquée.

## 5. Questions de compréhension

1. **Pourquoi passer le LLM en paramètre ?** La fonction reçoit une interface simple qui transforme une consigne en texte. Les tests injectent un faux LLM pour vérifier les cas valides et invalides de manière reproductible. Un appel en dur à Ollama introduirait une dépendance à un serveur et à un modèle absents de la CI du TP.
2. **Que prouve le test de relance ?** Il vérifie que la fonction appelle le faux LLM une seconde fois avec le message d'erreur et accepte sa réponse suivante. Cette deuxième réponse est programmée par le test. La capacité du vrai modèle à se corriger demande des essais séparés.
3. **Pourquoi le même modèle d'embedding ?** Les vecteurs des passages et des questions doivent appartenir au même espace. Deux modèles peuvent donner des vecteurs de taille identique dont les dimensions représentent des informations différentes. Dans ce cas, le cosinus ne fournit plus de classement comparable.
4. **Que signifie un score de 0,40 ?** Il représente une similarité dans l'espace du modèle. Son interprétation dépend des scores concurrents et de la qualité des passages sur les questions de test. Un passage peut être classé premier et manquer quand même la réponse, comme dans le cas du 14 avril.

## 6. Le rendu Git

Branche, commits, lien de la pull request et état de la CI à renseigner lors du rendu GitHub.

## 7. Ce qui reste à vérifier

L'évaluation porte sur quinze questions. Pour savoir si le choix reste pertinent sur de nouveaux documents, il faudrait mesurer sur d'autres formulations et vérifier l'effet du découpage sur les entrées datées des registres. Au sprint suivant, il faudra aussi vérifier si le LLM exploite correctement les trois passages lorsqu'une consigne précise se trouve au milieu d'un extrait de 150 mots.
