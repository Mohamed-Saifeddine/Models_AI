# TP8 · Du message d’atelier à la recherche documentaire

**MaintAI · Séance 10 · 23 décembre 2026**
**Groupe G1 · Marwa Khabarate** Réalisation assistée par Codex sur le poste Windows.

## 1. Mise en place et contrôles

Le projet de départ a été copié dans `TP8/Marwa_Khabarate_TP8`, avec le workflow à la racine du dépôt local. Python 3.14.3 utilise les dépendances présentes sur ce poste. Les métadonnées du paquet local ont été générées avec setuptools. Le manque d’espace a interrompu le téléchargement de `qwen3-embedding:0.6b`. Toutes les mesures sémantiques utilisent **bge-m3:567m** pour les questions et les documents. Les scores ne sont donc pas directement comparables à ceux de Qwen Embedding.


~~~~
ollama list
NAME                    ID              SIZE      MODIFIED
bge-m3:567m             790764642607    1.2 GB    29 hours ago
qwen3-vl:2b-instruct    afc393e3572c    1.9 GB    3 weeks ago
qwen3-vl:2b             0635d9d857d4    1.9 GB    3 weeks ago
qwen2.5:1.5b            65ec06548149    986 MB    4 weeks ago
all-minilm:latest       1b226e2802db    45 MB     4 weeks ago
mistral:latest          6577803aa9a0    4.4 GB    4 months ago
llama3.2:latest         a80c4f17acd5    2.0 GB    5 months ago
~~~~

Le premier lancement a rencontré une saturation du disque. Sur le code de départ, après récupération d’espace, les 16 échecs des sprints se sont ajoutés à trois problèmes de suivi MLflow liés à l’accès aux fichiers temporaires.

~~~~
18 failed, 54 passed, 5 warnings, 1 error in 265.13s (0:04:25)
~~~~

Après implémentation, avec un répertoire temporaire accessible, la suite fournie donne

~~~~
73 passed, 5 warnings in 306.08s (0:05:06)
~~~~

Les 23 tests LLM et RAG et les cinq tests supplémentaires passent aussi ensemble (28/28). Le contrôle Ruff est passé.

## 2. Extraction d’un incident

**Prévision consignée avant les essais** — 1/5 sans schéma et 5/5 avec. Les [hypothèses détaillées](PREDICTIONS.md) distinguent la forme du JSON et les valeurs attendues.

**Résultat** — 0/5 à la première réponse libre et 5/5 à la sortie du programme avec schéma. Les balises Markdown sont présentes cinq fois. Une fois retirées, les noms des clés et le vocabulaire empêchent toujours la validation. Une réponse qui passe Pydantic peut décrire un autre incident.


~~~~python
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
    for essai in range(2):
        brut = llm(consigne)
        try:
            return Incident.model_validate_json(brut)
        except ValidationError as erreur:
            if essai == 1:
                raise ValueError("Le LLM n'a pas produit de JSON valide") from erreur
            consigne += f"\nRéponse invalide : {erreur.errors()[0]['msg']}. Corrige le JSON."
~~~~

### Les cinq exécutions

Les durées incluent le lancement de Python. Le premier appel peut également inclure le chargement du modèle. Les essais mesurent la latence sur cette machine en activité.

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

### Vérification de la fidélité

La presse chauffe **et** vibre. Le choix de « vibration » est défendable mais fait disparaître la surchauffe du champ catégoriel. Pour P7, « autre » et le niveau 2 divergent de la grille prévue. Le texte n’impose aucun niveau numérique, donc cet écart ne prouve pas à lui seul une erreur.

**Cas valide mais faux obtenu à température 1, essai 2.** Pour « la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin », le modèle a répondu

~~~~json
{
  "machine": "la presse 3",
  "symptome": "autre",
  "urgence": 3,
  "temperature_c": 85
}
~~~~

« autre » ne correspond à aucun des deux symptômes cités alors que « vibration » et « surchauffe » font partie des choix autorisés. Le champ unique impose de perdre un symptôme, mais rien ne contraint le modèle à écarter les deux.

Un contrôle supplémentaire distingue la consigne thermique de la mesure. Message envoyé — « Le technicien confirme une fuite sur P7, urgence 1. La température n'a pas été mesurée, 75 °C est la consigne et non la mesure. »

~~~~
{"machine": "P7", "symptome": "fuite", "urgence": 1, "temperature_c": 75.0}
~~~~

Le programme accepte 75 °C alors que cette valeur est une consigne. La température mesurée aurait dû rester `null`. Ce cas montre directement que le schéma ne vérifie pas la provenance d’une valeur pourtant dans les bornes.

## 3. Recherche par le sens

**Prévision** — 30 mots en tête au rang 1 grâce à la précision et 150 mots en tête à trois grâce au contexte. La mesure exige à la fois le fichier attendu et le texte de référence dans le même passage. Une question représente 6,7 points sur ce jeu.

| Mots / chevauchement | Morceaux | Index (s) | hit@1 | hit@3 | Échecs au rang 1 | Échecs du top 3 |
|---|---:|---:|---:|---:|---|---|
| 30 / 10 | 118 | 88.39 | 11/15 | 14/15 | Q1, Q4, Q8, Q10 | Q10 |
| 60 / 15 | 55 | 64.57 | 13/15 | 15/15 | Q2, Q8 | aucune |
| 150 / 30 | 22 | 48.38 | 12/15 | 15/15 | Q2, Q7, Q11 | aucune |

Les durées du tableau proviennent de `comparaison.py` (lots de 12, questions encodées en amont, sauvegarde incluse). Les sorties CLI ci-dessous chronomètrent une seconde construction en une requête par index. Les charges CPU et mémoire varient. Les temps ne constituent pas une moyenne.

La prévision à 30 mots au rang 1 est infirmée (11/15 contre 12/15 à 150). Celle du top 3 est confirmée entre ces deux tailles (14/15 contre 15/15). Le meilleur compromis sans titre est **60 mots avec 15 mots communs**. Les 55 extraits donnent 13/15 au premier rang et 15/15 dans les trois premiers, avec au plus 180 mots à lire pour trois extraits.

**Exemple de classement imparfait** — « Le moteur de la presse est brûlant, faut-il l'arrêter ? » À 60 mots, le premier résultat est `rapport_incident_2024_03.md` (0.636). Il parle de la même presse et d’un arrêt, ce qui explique probablement sa proximité. Le seuil demandé apparaît au rang 2 dans `procedure_surchauffe.md` (0.586). Un récit d’incident et une procédure ont des fonctions différentes.

> # Rapport d'incident : presse 3, mars 2024 ## Faits Le 12 mars, la presse 3 s'est arrêtée en pleine production. Le technicien de nuit avait relevé une vibration de 18 mm/s deux heures plus tôt, sans arrêter la machine. ## Cause Un roulement du moteur de la pompe hydraulique était détruit, faute de graissage depuis plus de six mois.

### Implémentation

~~~~python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    morceaux = []
    for debut in range(0, len(mots), taille - chevauchement):
        morceaux.append(" ".join(mots[debut:debut + taille]))
        if debut + taille >= len(mots):
            break
    return morceaux

def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    if k <= 0:
        return []
    q = normaliser(embed([question]))[0]
    scores = index.vecteurs @ q
    ordre = np.argsort(-scores, kind="stable")[:k]
    return [dict(index.morceaux[i], score=round(float(scores[i]), 3)) for i in ordre]
~~~~

### Indexation, évaluation et question sur les vibrations

~~~~
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 82 s -> index/
hit@3 = 0.93 (14/15 questions)
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
hit@1 = 0.73 (11/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 42 s -> index/
hit@3 = 1.00 (15/15 questions)
hit@1 = 0.80 (12/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Il y a une flaque d'huile sous le tour, que faire ?
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
55 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 61 s -> index/
0.654  procedure_vibration.md           et 15 mm/s, la machine reste en service mais une inspection est progra...
0.650  procedure_vibration.md           # Procédure : vibration anormale Cette procédure s'applique à toutes l...
0.629  rapport_incident_2024_03.md      15 mm/s, la machine doit être arrêtée dans l'heure, même la nuit. Le p...
hit@3 = 1.00 (15/15 questions)
hit@1 = 0.87 (13/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
~~~~


## 4. Décision d’architecture

Voir [ADR 007](docs/adr/007-taille-des-morceaux.md) pour la taille retenue et son coût en contexte.

## 5. Questions de compréhension

1. **Pourquoi injecter le LLM ?** Un faux modèle donne des réponses contrôlées. GitHub Actions peut vérifier la logique sans serveur, sans téléchargement de poids et sans variabilité de génération.
2. **Que prouve le test du second essai ?** Il vérifie le nombre d’appels, le message de correction et l’acceptation de la seconde réponse programmée. Seule une mesure sur le vrai modèle permet d’estimer la fréquence de correction.
3. **Pourquoi garder le même encodeur ?** Les coordonnées doivent représenter les mêmes directions pour la question et le corpus. Deux modèles de même dimension peuvent employer des espaces incompatibles. Un changement impose de reconstruire l’index.
4. **Un cosinus de 0,40 suffit-il ?** Il faut le comparer aux autres scores et à des exemples annotés avec le même modèle. Sur une question sans réponse, le meilleur passage peut encore être hors sujet.

## 6. Rendu Git

Le rendu se trouve dans TP8/Marwa_Khabarate_TP8 sur la branche main du dépôt Mohamed-Saifeddine/Models_AI. Le [workflow dédié](../../.github/workflows/ci-marwa-tp8.yml) lance les tests dans ce dossier. Les résultats locaux figurent en section 1. Les [exécutions GitHub Actions](https://github.com/Mohamed-Saifeddine/Models_AI/actions/workflows/ci-marwa-tp8.yml) permettent de vérifier le résultat distant.

## 7. Limites et ticket de sortie

La validation contrôle les champs, l’injection du LLM isole les tests et l’encodeur commun rend les scores comparables. Reste à déterminer un seuil d’abstention sur des demandes sans réponse et à faire valider la grille d’urgence par un technicien. Les quinze questions actuelles possèdent toutes une réponse dans le corpus.
