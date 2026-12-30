# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Nom :** Sara Hajdaoui  ·  **Date :** 30/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP10.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).
> Quand une partie demande une **prédiction**, écrivez-la **avant** d'exécuter, et ne la corrigez pas ensuite.

---

## 1. Mise en place (dans `TP/TP10`)

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
27 failed, 106 passed
```

La suite est lancée en quatre groupes de fichiers en parallèle ; les nombres sont la somme des quatre dernières lignes. Les 27 échecs : 9
dans `test_evaluation.py`, 7 dans `test_explain.py` et `test_explain_api.py`, 11 dans `test_comportement.py` et `test_model_card.py`.

Machine : MacBook Apple M4 Pro, macOS, Python 3.11.

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction.** Avec une panne ratée à 10 000 DH et une fausse alerte à 1 500 DH, le seuil le moins cher sera-t-il plus haut ou plus bas que 0,3 ? Pourquoi ?

**Plus bas.** Une panne ratée coûte presque sept fois plus qu'une fausse alerte : mieux vaut accepter des alertes en trop pour rater
moins de pannes, donc alerter dès une probabilité plus faible.

Vos fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` :

```python
def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Les quatre cases : vrais positifs, faux positifs, faux négatifs, vrais négatifs."""
    m = {"vp": 0, "fp": 0, "fn": 0, "vn": 0}
    for y, p in zip(y_vrai, proba):
        alerte = p >= seuil
        if alerte and y == 1:
            m["vp"] += 1
        elif alerte:
            m["fp"] += 1
        elif y == 1:
            m["fn"] += 1
        else:
            m["vn"] += 1
    return m


def metriques(m: dict) -> dict:
    """Rappel, précision et F1 à partir de la matrice ; 0 quand la division est impossible."""
    pannes, alertes = m["vp"] + m["fn"], m["vp"] + m["fp"]
    rappel = m["vp"] / pannes if pannes else 0.0
    precision = m["vp"] / alertes if alertes else 0.0
    somme = rappel + precision
    f1 = 2 * rappel * precision / somme if somme else 0.0
    return {"rappel": round(rappel, 3), "precision": round(precision, 3), "f1": round(f1, 3)}


def cout(m: dict, cout_panne: float, cout_alerte: float) -> float:
    """Une panne ratée coûte cout_panne ; une fausse alerte coûte cout_alerte."""
    return m["fn"] * cout_panne + m["fp"] * cout_alerte


def meilleur_seuil(lignes: list[dict]) -> dict:
    """Le seuil de plus faible coût ; à coût égal, le plus haut (moins d'alertes)."""
    return min(lignes, key=lambda ligne: (ligne["cout"], -ligne["seuil"]))


def seuil_theorique(cout_panne: float, cout_alerte: float) -> float:
    """Le seuil qui minimise le coût si les probabilités du modèle sont justes (bien calibrées)."""
    # p × cout_panne > (1 - p) × cout_alerte  <=>  p > cout_alerte / (cout_alerte + cout_panne)
    return cout_alerte / (cout_alerte + cout_panne)
```

Sortie de `python -m maintai.evaluation` :

```
 seuil   VP   FP   FN   VN  rappel précision     F1   coût (DH)
  0.05  132  229    4  635   0.971     0.366  0.531     383,500
  0.10  125  163   11  701   0.919     0.434  0.590     354,500
  0.15  119  119   17  745   0.875     0.500  0.636     348,500  <- le moins cher
  0.20  114   96   22  768   0.838     0.543  0.659     364,000
  0.25  108   78   28  786   0.794     0.581  0.671     397,000
  0.30  102   62   34  802   0.750     0.622  0.680     433,000
  0.35   98   53   38  811   0.721     0.649  0.683     459,500
  0.40   93   47   43  817   0.684     0.664  0.674     500,500
  0.45   87   37   49  827   0.640     0.702  0.669     545,500
  0.50   78   28   58  836   0.574     0.736  0.645     622,000
  0.55   72   22   64  842   0.529     0.766  0.626     673,000
  0.60   65   18   71  846   0.478     0.783  0.594     737,000
  0.65   62   15   74  849   0.456     0.805  0.582     762,500
  0.70   55   10   81  854   0.404     0.846  0.547     825,000
  0.75   49    5   87  859   0.360     0.907  0.516     877,500
  0.80   37    4   99  860   0.272     0.902  0.418     996,000
  0.85   33    2  103  862   0.243     0.943  0.386   1,033,000
  0.90   22    1  114  863   0.162     0.957  0.277   1,141,500
  0.95   13    0  123  864   0.096     1.000  0.174   1,230,000
Seuil théorique : 0.130 ; seuil mesuré le moins cher : 0.15
Pour l'adopter : python -m maintai.train --threshold 0.15
```

| | Seuil 0,3 (avant) | Meilleur F1 | Le moins cher |
|---|---|---|---|
| seuil | 0,30 | 0,35 | 0,15 |
| rappel / précision | 0,750 / 0,622 | 0,721 / 0,649 | 0,875 / 0,500 |
| coût pour 1 000 relevés (DH) | 433 000 | 459 500 | 348 500 |

Pourquoi le seuil du meilleur F1 n'est-il pas le moins cher ?

Le F1 donne le même poids au rappel et à la précision, sans connaître les prix. Ici, une panne ratée coûte 6,7 fois une fausse alerte. En
passant de 0,35 à 0,15, on ajoute 66 fausses alertes (99 000 DH) mais on évite 21 pannes ratées (210 000 DH) : 111 000 DH de moins, alors
que le F1 baisse de 0,683 à 0,636.

**Retour sur la prédiction.** Juste : 0,15 est plus bas que 0,3, et proche du seuil théorique (0,130). Fin du sprint 1, avec 0,15 dans
`config.py` : `17 failed, 116 passed`.

## 3. Sprint 2 : expliquer le modèle

**Prédiction** (demandée par le polycopié). Dans quel ordre les quatre variables compteront-elles ?

**Vibration, température, charge, heures.** Dans la règle de `maintai/dataset.py`, je multiplie chaque coefficient par l'écart-type de sa
variable : vibration 0,6 × 2,1 ≈ 1,27 ; température 0,08 × 10 = 0,80 ; charge 0,03 × 23 ≈ 0,69 ; heures 0,00008 × 5 774 ≈ 0,46.

Sortie de `python -m maintai.explain` :

```
Coefficients (effet d'un écart-type sur le logit) : {'temperature_c': 1.37, 'vibration_mm_s': 2.164, 'load_pct': 1.248, 'runtime_hours': 0.718}
Importance par permutation (baisse de l'average precision) : {'temperature_c': 0.171, 'vibration_mm_s': 0.519, 'load_pct': 0.162, 'runtime_hours': 0.055}
Relevé : {'temperature_c': 72.5, 'vibration_mm_s': 6.1, 'load_pct': 85.0, 'runtime_hours': 15000}
  base (relevé moyen) : -3.728
  vibration_mm_s   +3.125
  temperature_c    +1.733
  load_pct         +1.313
  runtime_hours    +0.619
  logit = +3.062  ->  probabilité 0.9553
  le modèle donne : 0.9553
```

L'ordre des variables (coefficients, puis permutation) est-il le même ? Est-il celui que vous attendiez en lisant `maintai/dataset.py` ?

Oui, le même ordre pour les deux méthodes : vibration, température, charge, heures. C'est aussi celui de la prédiction. L'écart entre
la température et la charge est petit (1,370 contre 1,248 ; 0,171 contre 0,162), alors que la vibration domine nettement. Comparer
directement les coefficients de la règle (0,6 ; 0,08 ; 0,03 ; 0,00008) serait trompeur : ils dépendent des unités.

Vos fonctions `importance_globale`, `contributions` et la route `/v1/explain` :

```python
def importance_globale(model) -> dict:
    """Le coefficient de chaque variable standardisée : l'effet d'un écart-type sur le logit."""
    coefs = model.named_steps["clf"].coef_[0]
    return {f: round(float(c), 3) for f, c in zip(FEATURES, coefs)}


def contributions(model, releve: dict) -> dict:
    """Valeurs SHAP exactes d'un relevé, sur l'échelle du logit."""
    clf = model.named_steps["clf"]
    z = model.named_steps["scale"].transform(pd.DataFrame([releve])[FEATURES])[0]
    contribs = {f: float(c * v) for f, c, v in zip(FEATURES, clf.coef_[0], z)}
    base = float(clf.intercept_[0])
    logit = base + sum(contribs.values())
    triees = sorted(contribs.items(), key=lambda fv: abs(fv[1]), reverse=True)
    return {
        "base": round(base, 3),
        "contributions": {f: round(v, 3) for f, v in triees},
        "logit": round(logit, 3),
        "probabilite": round(1 / (1 + math.exp(-logit)), 4),
    }


@router.post("/explain", response_model=ExplicationOut)
def explain(reading: SensorReading) -> ExplicationOut:
    """TP10 : la probabilité, et ce que chaque variable y a contribué."""
    predictor = state.get("predictor")
    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail="Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API",
        )
    return ExplicationOut(**contributions(predictor.model, reading.model_dump()))
```

Un relevé de votre choix envoyé à `/v1/explain` (dans `/docs`), et ce que vous diriez au chef d'équipe en une phrase :

```
POST /v1/explain   {"temperature_c": 66, "vibration_mm_s": 5.4, "load_pct": 45, "runtime_hours": 12000}
200
{"probabilite": 0.2608, "base": -3.728,
 "contributions": {"vibration_mm_s": 2.417, "temperature_c": 0.842, "load_pct": -0.819, "runtime_hours": 0.246}}
```

« Inspectez cette machine en priorité : le modèle estime le risque de panne à 26 %, au-dessus de notre seuil de 15 %, surtout parce qu'elle
vibre plus que d'habitude (5,4 mm/s pour 3 en moyenne) et chauffe un peu ; sa charge modérée réduit le risque. »

Vérifié sur l'API lancée par `uvicorn` : `/v1/predict` donne la même probabilité (0,2608, `alert: true`), et `/v1/explain` sans clé rend
401. Avec l'ancien seuil de 0,30, cette machine n'aurait pas été signalée. Fin du sprint 2 : `10 failed, 123 passed`.

## 4. Sprint 3 : tester le comportement, documenter, livrer

Vos tests de `tests/test_comportement.py` :

```python
@pytest.mark.parametrize("variable", FEATURES)
def test_plus_d_usure_ne_fait_jamais_baisser_le_risque(model, variable):
    plus_use = {**NORMAL, variable: NORMAL[variable] + HAUSSES[variable]}
    assert proba(model, plus_use) > proba(model, NORMAL)


def test_l_ordre_des_champs_ne_change_rien(model):
    a_l_envers = dict(reversed(list(NORMAL.items())))
    assert list(a_l_envers) != list(NORMAL)
    assert proba(model, a_l_envers) == pytest.approx(proba(model, NORMAL))


def test_une_machine_tres_usee_declenche_une_alerte(model):
    usee = {"temperature_c": 85.0, "vibration_mm_s": 9.0, "load_pct": 95.0, "runtime_hours": 19000}
    assert proba(model, usee) >= get_settings().threshold
```

Classez les fichiers de `tests/` par niveau (un fichier peut apparaître deux fois) :

| Niveau | Fichiers |
|---|---|
| données (colonnes attendues, fichier refusé, découpage stratifié) | `test_data.py`, `test_monitoring.py` (dérive) |
| modèle (meilleur que la baseline, qualité minimale, direction, invariance, explications) | `test_train.py`, `test_comportement.py`, `test_evaluation.py`, `test_explain.py`, `test_tracking.py` |
| API (une requête HTTP, son code et sa réponse : 200, 401, 403, 422, 503) | `test_api.py`, `test_security.py`, `test_explain_api.py`, `test_assistant_api.py`, `test_monitoring.py` (journal, `/stats`) |
| client et interface (le client Python, l'application Streamlit) | `test_client.py`, `test_ui.py`, `test_cli.py` |
| RAG et LLM (recherche, réponses citées, injections, avec un faux LLM) | `test_llm.py`, `test_rag.py`, `test_answer.py`, `test_securite_rag.py`, `test_assistant_api.py` (faux LLM) |
| livraison (paquet, Docker, CI, fiche du modèle) | `test_package.py`, `test_docker.py`, `test_ci.py`, `test_model_card.py` |

La fiche `docs/model_card.md` est remplie (`tests/test_model_card.py` passe) : **oui**. Fin du sprint 3, après `pip install -e .` : `133 passed`.

Le tag `v1.0.0` et l'image publiée sur `ghcr.io` (lien) :

Le tag [`v1.0.0`](https://github.com/Mohamed-Saifeddine/Models_AI/releases/tag/v1.0.0) du groupe a été posé par Mohamed sur `main`, et la
[CI du tag](https://github.com/Mohamed-Saifeddine/Models_AI/actions/runs/52798239021) a publié `ghcr.io/mohamed-saifeddine/maintai:v1.0.0`.
Cette image est construite à partir du dossier de Mohamed. La mienne est construite en local (`docker build -t maintai:1.0.0 .`) : dans le
conteneur, `/v1/explain` rend bien 0,9553 pour le relevé de l'énoncé.

## 5. Décision : l'ADR 009 « le seuil par le coût »

Copiez `docs/adr/000-modele.md` en `docs/adr/009-seuil-par-le-cout.md`. Les coûts retenus, le seuil choisi, ce qu'il coûte et ce qu'il change pour l'atelier (nombre d'alertes, pannes encore ratées).

Rédigé : [docs/adr/009-seuil-par-le-cout.md](docs/adr/009-seuil-par-le-cout.md). En bref : 10 000 DH la panne ratée, 1 500 DH la fausse
alerte, seuil 0,15, 348 500 DH pour 1 000 relevés (84 500 de moins qu'à 0,30). L'atelier reçoit 238 alertes au lieu de 164, et 17 pannes
passent encore au lieu de 34.

## 6. Questions de compréhension

1. Le modèle a une exactitude de 0,864, exactement comme la méthode qui ne prédit jamais de panne. Est-il inutile ?
   Non. Au seuil 0,15, il voit 119 pannes sur 136 ; l'autre méthode n'en voit aucune. Les erreurs coûtent 348 500 DH contre 1 360 000 DH.
   Comme 86,4 % des relevés sont sans panne, l'exactitude récompense celui qui ne dit jamais rien.
2. Un collègue propose le seuil 0,5 « parce que c'est le milieu ». Que lui répondez-vous, chiffres à l'appui ?
   À 0,5, on rate 58 pannes sur 136 au lieu de 17, et le coût passe de 348 500 à 622 000 DH. L'exactitude y est pourtant meilleure (0,914
   contre 0,864). Le milieu n'est le bon seuil que si les deux erreurs coûtent pareil : 1 500 / (1 500 + 1 500) = 0,5.
3. Pour ce modèle, base + contributions = logit. Pourquoi ce calcul exact ne marcherait-il pas tel quel pour une forêt aléatoire ?
   Une forêt n'a ni coefficients ni intercept : elle fait la moyenne d'arbres pleins de seuils, et l'effet d'une variable dépend des autres.
   On ne peut donc pas écrire « coefficient × valeur ». Les valeurs SHAP existent quand même, mais il faut les calculer autrement (TreeSHAP),
   avec comme base la prédiction moyenne.
4. Un test de comportement échoue après un nouvel entraînement, alors que tous les tests unitaires passent. Que s'est-il probablement passé ?
   Le code est bon, c'est le modèle qui a changé, sans doute à cause des données : colonnes inversées, unité différente, étiquettes fausses
   ou trop peu d'exemples. Il ne faut pas livrer ce modèle, mais comparer les données du run (`data_md5` dans MLflow) à celles du précédent.

## 7. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?), tag :

- Branche locale : `tp10`. Les prédictions sont dans un commit **antérieur** aux mesures (`TP10 : prédictions du compte rendu, avant toute
  mesure`), puis un commit par sprint.
- En local : `133 passed` ; `ruff check maintai tests ui` : `All checks passed!`
- Dépôt de groupe : branche `sara/tp10`, dossier `TP10/Hajdaoui_Sara_TP10/`, avec les fichiers écrits ou modifiés.
- Lien de la pull request : https://github.com/Mohamed-Saifeddine/Models_AI/pull/28
- La CI du dépôt teste le projet indiqué dans son `ci.yml` (`TP10/Mohamed_Saifeddine_TP10`), pas ce dossier : la preuve pour mon code est
  `133 passed` en local.
- Tag : `v1.0.0`, commun au groupe, déjà posé (section 4).

## 8. Ce qui reste flou

*(à compléter)*
