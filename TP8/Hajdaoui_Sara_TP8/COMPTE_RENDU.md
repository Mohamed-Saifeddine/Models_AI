# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Nom :** Sara Hajdaoui  ·  **Date :** 23/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP8.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).
> Quand une partie demande une **prédiction**, écrivez-la **avant** d'exécuter, et ne la corrigez pas ensuite.

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                    ID              SIZE      MODIFIED
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    About a minute ago
qwen2.5:1.5b            65ec06548149    986 MB    About a minute ago
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
16 failed, 57 passed, 4 warnings in 44.44s
```

Machine : MacBook Apple M4 Pro, 24 Go de mémoire, macOS, Python 3.11, Ollama 0.40.16.

Essai de la feuille d'installation (« à quoi sert un capteur de vibration sur une machine ? ») : réponse en **1,0 s** (modèle à
charger), puis **0,2 s**. Le modèle occupe 1,2 Go en mémoire (`ollama ps`). La même question posée deux fois a donné **deux
réponses différentes** :

```
Un capteur de vibration détecte les mouvements vibratoires pour surveiller l'état du matériel et anticiper des défaillances.
Un capteur de vibration sur une machine détecte et transmet les mouvements vibratifs pour surveiller la condition physique du matériel.
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : **0 sur 5** (le modèle entourera son JSON de backticks ou inventera des valeurs)  ·  Avec : **5 sur 5**
(le schéma interdit toute autre forme).

Votre classe `Incident` et votre fonction `extraire_incident` :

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
    demande = consigne
    for _ in range(2):                          # un premier essai, puis une seule seconde chance
        brut = llm(demande)
        try:
            return Incident.model_validate_json(brut)          # lit le JSON ET vérifie les règles
        except ValidationError as err:
            demande = f"{consigne}\n\nRéponse invalide : {err.errors()[0]['msg']}. Corrige-la."
    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

Sortie de `python -m maintai.llm "..."` pour deux messages, et le temps de réponse :

```
$ python -m maintai.llm "la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin"
{"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}      1,96 s (chargement du modèle)
$ python -m maintai.llm "Compresseur C2 : bruit métallique au démarrage, rien d'urgent"
{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}       0,42 s
$ python -m maintai.llm "fuite d'huile sous le tour T1, la flaque grandit, j'ai arrêté la machine"
{"machine": "T1", "symptome": "fuite", "urgence": 2, "temperature_c": null}                   0,39 s
$ python -m maintai.llm "convoyeur 4 à l'arrêt complet, la ligne est bloquée"
{"machine": "Convoyeur 4", "symptome": "arret", "urgence": 3, "temperature_c": null}          0,45 s
$ python -m maintai.llm "pompe P7 un peu chaude (62 degrés) mais tourne normalement"
{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}             0,44 s
```

**Mesure.** Sans le schéma : **0 sur 5**, même après la seconde chance (JSON entouré de backticks, champs traduits en `symptom` et
`urgency`, symptôme en texte libre). Avec : **5 sur 5**. La prédiction était juste.

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

Message : « pompe P7 un peu chaude (62 degrés) mais tourne normalement ». Réponse : `symptome: "autre"`, `urgence: 2`,
62 °C. Le symptôme est faux : une pompe chaude, c'est `surchauffe`. L'urgence est trop haute : la machine tourne
normalement (1 attendu). Pydantic accepte, car « autre » et 2 sont des valeurs permises : il vérifie la **forme**, pas le **sens**.
Autre exemple, plus gênant : la fuite du tour T1 est classée urgence 2 alors que la machine est arrêtée ; l'organisation de la
maintenance prévoit 3 (appel immédiat d'un technicien).

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

Meilleur hit@3 : **150 mots** (0,95 environ, contre 0,80) : un grand morceau contient plus souvent la réponse, et trois
grands morceaux couvrent presque un document. Meilleur hit@1 : **30 mots** (0,70 environ, contre 0,60) : un petit morceau ne
parle que d'une chose, son vecteur est plus précis.

Vos fonctions `decouper` et `chercher` :

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    pas = taille - chevauchement
    # Le dernier morceau est le premier qui atteint la fin du texte : on ne commence pas un morceau
    # dont tous les mots seraient déjà dans le précédent.
    debuts = range(0, max(len(mots) - chevauchement, 1), pas)
    return [" ".join(mots[d:d + taille]) for d in debuts]


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    q = normaliser(embed([question]))[0]
    scores = index.vecteurs @ q                         # un cosinus par morceau, en une seule opération
    meilleurs = np.argsort(scores)[::-1][:k]            # argsort trie du plus petit au plus grand
    return [{**index.morceaux[i], "score": round(float(scores[i]), 3)} for i in meilleurs]
```

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) pour vos deux tailles :

```
$ python -m maintai.rag.index
55 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 6 s
hit@3 = 0.87 (13/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
hit@1 = 0.53 (8/15 questions)

$ python -m maintai.rag.index --question "Que faire si la vibration dépasse 15 mm/s ?"
0.670  procedure_vibration.md           # Procédure : vibration anormale Cette procédure s'applique à toutes l...
0.637  procedure_vibration.md           et 15 mm/s, la machine reste en service mais une inspection est progra...
0.582  procedure_vibration.md           dans le registre de maintenance. La remise en service n'est autorisée ...

$ python -m maintai.rag.index --taille 30 --chevauchement 10
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 2 s
hit@3 = 0.80 (12/15 questions)
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
hit@1 = 0.53 (8/15 questions)

$ python -m maintai.rag.index --taille 150 --chevauchement 30
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 1 s
hit@3 = 0.87 (13/15 questions)
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
hit@1 = 0.67 (10/15 questions)
```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 2,2 | 0,53 | 0,80 |
| 60, 15 | 55 | 1,5 | 0,53 | 0,87 |
| 150, 30 | 22 | 1,1 | 0,67 | 0,87 |

(Durées mesurées à part, une fois le modèle d'embedding en mémoire ; les 6 s ci-dessus comprennent son chargement.)

**Écart avec la prédiction.** hit@3 : 150 mots est bien devant 30 mots (0,87 contre 0,80), mais de moins loin que prévu. hit@1 : la
prédiction était **fausse**, 150 mots gagne aussi (0,67 contre 0,53). Un morceau de 30 mots est précis, mais il a souvent perdu
le nom de la machine ou la fin de la phrase : le premier trouvé parle du bon sujet sans contenir la réponse. Avec 15 questions,
un écart d'une ou deux questions reste fragile.

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

À 60 mots : « Tous les combien faut-il vidanger l'huile de la presse hydraulique ? ». En premier vient le **début** de la bonne
notice (0,575) : « Notice : presse hydraulique PH-200… réservoir de 250 litres d'huile… contrôle visuel… ». Il parle de presse,
d'hydraulique et d'huile, mais s'arrête avant la réponse. Le morceau qui la contient (« Toutes les 4 000 heures : vidange complète de
l'huile ») n'est que **8e** (0,459) : le découpage l'a séparé du titre, il ne dit plus de quelle machine il parle, et il mélange
filtres, joints et pannes.

## 4. Décision : l'ADR 007 « taille des morceaux »

Dans `docs/adr/007-taille-des-morceaux.md` : **60 mots, chevauchement 15**. Même hit@3 que 150 mots (0,87), pour 2,5 fois moins de
texte à faire lire au LLM en séance 11.

## 5. Questions de compréhension

1. Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?
   Pour pouvoir remplacer le vrai modèle par un faux dans les tests, et changer de modèle sans toucher à la fonction. Sinon, elle
   appellerait Ollama directement ; la machine de GitHub n'a ni Ollama ni les modèles : `ConnectError`, et une CI toujours rouge.
2. Votre test `test_une_reponse_invalide_est_renvoyee_une_fois_avec_l_erreur` passe. Prouve-t-il que le vrai modèle corrige ses erreurs ?
   Non. Il prouve que **notre code** renvoie l'erreur une fois et lit la seconde réponse ; la « correction » est écrite d'avance dans le
   faux LLM. Sans schéma, le vrai modèle n'a d'ailleurs corrigé aucun des 5 messages à la seconde chance.
3. Pourquoi faut-il le même modèle d'embedding pour l'index et pour les questions ?
   Chaque modèle a son propre espace : la même direction n'y veut pas dire la même chose. Un cosinus entre deux modèles n'a pas de
   sens, et si les vecteurs n'ont pas la même longueur, le calcul est impossible. Changer de modèle oblige à refaire l'index.
4. Un score de 0,40 entre une question et un morceau : est-ce une bonne correspondance ?
   On ne peut pas le dire seul, mais ici c'est plutôt faible : le polycopié donne 0,38 pour des phrases **sans rapport**, et nos bonnes
   réponses à la question sur la vibration sont vers 0,65. Un score sert à **classer** les morceaux d'une même question. Le premier est
   parfois faux avec 0,60 (moteur brûlant) et la bonne notice du compresseur n'a que 0,44.

## 6. Le rendu Git

- Branche : `sara/tp8`, partie de la branche `tp8` du groupe (starter). Les prédictions sont dans un commit **antérieur** aux mesures (`TP8 : prédictions du compte rendu, avant toute mesure`).
- `python -m pytest` : `73 passed` en local ; `ruff check maintai tests ui` : `All checks passed!`
- Lien de la pull request : https://github.com/Mohamed-Saifeddine/Models_AI/pull/21
- CI verte sur la pull request : oui, `73 passed` et image Docker construite
- Tag `tp8` : posé sur `main` après la fusion de la pull request

## 7. Ce qui reste flou

- Comment savoir si 15 questions de test suffisent pour choisir une taille de morceaux ?
- Comment empêcher le LLM d'obéir à une phrase piégée dans un document (`note_fournisseur_filtres.md`) ?
- Comment repérer automatiquement un incident valide mais faux ?
