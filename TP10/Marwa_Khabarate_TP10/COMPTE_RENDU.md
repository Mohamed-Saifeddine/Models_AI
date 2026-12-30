# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Groupe G1** · **Marwa Khabarate** · 30/12/2026

**Décision** — Au seuil de 0,15, le modèle détecte 119 pannes sur 136. Le coût estimé baisse de 84 500 DH pour 1 000 relevés par rapport au seuil initial.

## 1. Mise en place (dans `TP/TP10`)

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
27 failed, 106 passed, 4 warnings in 50.15s
```

[Capture des tests initiaux](docs/tests-initiaux.png) · [Capture de l’entraînement](docs/entrainement-initial.png)

Le modèle a été entraîné sur 4 000 relevés et évalué sur 1 000 autres. Au seuil de 0,30, il détecte 75 % des pannes, avec une précision de 62,2 % et une exactitude de 90,4 %. La méthode de référence atteint 86,4 % d’exactitude mais ne détecte aucune panne.

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction.** Avec une panne ratée à 10 000 DH et une fausse alerte à 1 500 DH, le seuil le moins cher sera-t-il plus haut ou plus bas que 0,3 ? Pourquoi ?

Hypothèse avant le balayage des seuils — Le seuil optimal devrait être inférieur à 0,30. Une panne manquée coûte environ 6,7 fois autant qu’une fausse alerte. Éviter une seule panne manquée reste donc rentable même si cela provoque six fausses alertes supplémentaires.

Implémentation des fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` :

```python
def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Les quatre cases : vrais positifs, faux positifs, faux négatifs, vrais négatifs."""
    m = {"vp": 0, "fp": 0, "fn": 0, "vn": 0}
    for panne, probabilite in zip(y_vrai, proba, strict=True):
        if probabilite >= seuil:
            m["vp" if panne == 1 else "fp"] += 1
        else:
            m["fn" if panne == 1 else "vn"] += 1
    return m


def metriques(m: dict) -> dict:
    """Rappel, précision et F1 à partir de la matrice ; 0 quand la division est impossible."""
    vp, fp, fn = m["vp"], m["fp"], m["fn"]
    rappel = vp / (vp + fn) if vp + fn else 0.0
    precision = vp / (vp + fp) if vp + fp else 0.0
    f1 = 2 * vp / (2 * vp + fp + fn) if 2 * vp + fp + fn else 0.0
    return {"rappel": round(rappel, 3), "precision": round(precision, 3), "f1": round(f1, 3)}


def cout(m: dict, cout_panne: float, cout_alerte: float) -> float:
    """Une panne ratée coûte cout_panne ; une fausse alerte coûte cout_alerte."""
    return m["fn"] * cout_panne + m["fp"] * cout_alerte


def meilleur_seuil(lignes: list[dict]) -> dict:
    """Le seuil de plus faible coût ; à coût égal, le plus haut (moins d'alertes)."""
    return min(lignes, key=lambda ligne: (ligne["cout"], -ligne["seuil"]))


def seuil_theorique(cout_panne: float, cout_alerte: float) -> float:
    """Le seuil qui minimise le coût si les probabilités du modèle sont justes (bien calibrées)."""
    if cout_panne < 0 or cout_alerte < 0 or cout_panne + cout_alerte == 0:
        raise ValueError("Les coûts doivent être positifs ou nuls et leur somme strictement positive.")
    return cout_alerte / (cout_panne + cout_alerte)
```

[Tests du sprint 1](docs/tests-evaluation.png) — `python -m pytest tests/test_evaluation.py` a donné `9 passed, 2 warnings in 27.34s`.

### Sortie de `python -m maintai.evaluation`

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

| Mesure | Initial | Meilleur F1 | Coût minimal |
|---|---:|---:|---:|
| Seuil | 0,30 | 0,35 | 0,15 |
| Rappel | 75,0 % | 72,1 % | 87,5 % |
| Précision | 62,2 % | 64,9 % | 50,0 % |
| F1 | 0,680 | 0,683 | 0,636 |
| Coût pour 1 000 relevés (DH) | 433 000 | 459 500 | 348 500 |

L’hypothèse est confirmée. Le F1 combine précision et rappel sans intégrer le prix des erreurs. En passant de 0,35 à 0,15, on évite 21 pannes manquées pour 66 fausses alertes supplémentaires. Le gain net vaut 21 × 10 000 − 66 × 1 500 = 111 000 DH.

### Réentraînement au seuil de 0,15

La commande `python -m maintai.train` confirme le nouveau seuil. Sur les 1 000 relevés de test, le rappel passe de 75 % à 87,5 %, la précision de 62,2 % à 50 % et l’exactitude de 90,4 % à 86,4 %. Le modèle détecte ainsi 119 pannes sur 136, contre 102 auparavant. [Voir la capture 8](docs/entrainement-seuil-015.png).

## 3. Sprint 2 · Expliquer une alerte

### Résultats de `python -m maintai.explain`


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


[Capture 9 · Explication du modèle](docs/explication-modele.png)

Les deux classements concordent. La vibration arrive en tête, suivie de la température, de la charge et enfin des heures de service. Ce résultat est cohérent avec `dataset.py`. Pour comparer les effets, il faut tenir compte des unités. Par exemple, un écart-type de température vaut environ 10 °C, ce qui fait varier le score du générateur de 0,08 × 10 = 0,8. Pour la vibration, un écart-type d’environ 2,12 mm/s le fait varier de 0,6 × 2,12 ≈ 1,27.

### Fonctions et route


```python
def importance_globale(model) -> dict:
    """Le coefficient de chaque variable standardisée : l'effet d'un écart-type sur le logit."""
    coefficients = model.named_steps["clf"].coef_[0]
    return {f: round(float(c), 3) for f, c in zip(FEATURES, coefficients, strict=True)}


def contributions(model, releve: dict) -> dict:
    """Valeurs SHAP exactes d'un relevé, sur l'échelle du logit."""
    clf = model.named_steps["clf"]
    z = model.named_steps["scale"].transform(pd.DataFrame([releve])[FEATURES])[0]
    effets = dict(zip(FEATURES, clf.coef_[0] * z, strict=True))
    base = float(clf.intercept_[0])
    logit = base + math.fsum(effets.values())
    ordre = sorted(effets, key=lambda f: abs(effets[f]), reverse=True)
    t = math.exp(-abs(logit))
    probabilite = 1 / (1 + t) if logit >= 0 else t / (1 + t)
    return {
        "base": round(base, 3),
        "contributions": {f: round(float(effets[f]), 3) for f in ordre},
        "logit": round(logit, 3),
        "probabilite": round(probabilite, 4),
    }


@router.post("/explain", response_model=ExplicationOut)
def explain(reading: SensorReading) -> ExplicationOut:
    """TP10 : la probabilité, et ce que chaque variable y a contribué."""
    predictor = state.get("predictor")
    if predictor is None:
        raise HTTPException(status_code=503, detail="Modèle non chargé")
    return ExplicationOut(**contributions(predictor.model, reading.model_dump()))
```


### Tests du sprint 2

La commande `python -m pytest tests/test_explain.py tests/test_explain_api.py` a exécuté 10 tests avec succès, dont 6 sur les explications et 4 sur l’API. Les avertissements de SQLAlchemy, de MLflow et de Starlette n’ont pas bloqué les tests. [Voir la capture 10](docs/tests-explication.png).

```text
10 passed, 3 warnings in 27.19s
```

### Relevé testé dans [Swagger](http://127.0.0.2:8000/docs) avec `POST /v1/explain`


```json
{"temperature_c": 72.5, "vibration_mm_s": 6.1, "load_pct": 85, "runtime_hours": 15000}
```


Le calcul local donne −3,728 + 3,125 + 1,733 + 1,313 + 0,619 = 3,062. La sigmoïde donne 0,9553, comme `predict_proba`. Dans Swagger, la requête a renvoyé **HTTP 200**. L’API confirme la probabilité de 95,53 % et les quatre contributions obtenues dans le terminal. La vibration contribue le plus au score de ce relevé.

**Réponse de `POST /v1/explain`**

```json
{
  "probabilite": 0.9553,
  "base": -3.728,
  "contributions": {
    "vibration_mm_s": 3.125,
    "temperature_c": 1.733,
    "load_pct": 1.313,
    "runtime_hours": 0.619
  }
}
```

**Message au chef d’équipe** — Le risque estimé atteint 95,53 %, surtout à cause du niveau de vibration dans le calcul du modèle, donc je recommande de contrôler en priorité la vibration et la température de cette machine.

## 4. Sprint 3 · Vérifier le comportement et documenter


```python
"""TP10 · sprint 3 : tester le comportement du modèle, et pas seulement le code.

Trois familles :
  - la qualité minimale : le modèle doit rester au-dessus d'un niveau convenu, sinon la CI est rouge ;
  - les tests de direction : plus de vibration ne doit jamais faire baisser le risque ;
  - les tests d'invariance : ce qui ne doit rien changer ne change rien.
"""
import joblib
import pandas as pd
import pytest

from maintai.config import FEATURES, get_settings
from maintai.evaluation import matrice_confusion, metriques

NORMAL = {"temperature_c": 60.0, "vibration_mm_s": 3.0, "load_pct": 60.0, "runtime_hours": 10000}
HAUSSES = {"temperature_c": 10, "vibration_mm_s": 2, "load_pct": 20, "runtime_hours": 5000}


@pytest.fixture
def model(trained_model):
    return joblib.load(trained_model / "models" / "model.joblib")


def proba(model, releve: dict) -> float:
    return float(model.predict_proba(pd.DataFrame([releve])[FEATURES])[0, 1])


def test_qualite_minimale_au_seuil_choisi(model, trained_model):
    from maintai.data import load_data, split

    _, X_test, _, y_test = split(load_data(trained_model / "sensors.csv"))
    p = model.predict_proba(X_test)[:, 1]
    m = metriques(matrice_confusion(list(y_test), list(p), get_settings().threshold))
    assert m["rappel"] >= 0.85        # au plus 15 % des pannes ratées (ADR 009)
    assert m["precision"] >= 0.45     # au moins une alerte sur deux est une vraie panne, à peu près


@pytest.mark.parametrize("variable", FEATURES)
def test_plus_d_usure_ne_fait_jamais_baisser_le_risque(model, variable):
    modifie = {**NORMAL, variable: NORMAL[variable] + HAUSSES[variable]}
    assert proba(model, modifie) > proba(model, NORMAL)


def test_l_ordre_des_champs_ne_change_rien(model):
    inverse = dict(reversed(NORMAL.items()))
    assert proba(model, inverse) == pytest.approx(proba(model, NORMAL))


def test_une_machine_tres_usee_declenche_une_alerte(model):
    usee = {"temperature_c": 85, "vibration_mm_s": 9, "load_pct": 95, "runtime_hours": 19000}
    assert proba(model, usee) >= get_settings().threshold
```


Le test de qualité exige un rappel d’au moins 85 % et une précision d’au moins 45 %. Les valeurs observées de 87,5 % et 50 % satisfont ces deux critères. Les autres tests vérifient la direction des variations, l’invariance à l’ordre des champs et le déclenchement sur une machine très usée.

| Niveau | Fichiers de tests |
|---|---|
| Données | test_data.py, test_train.py |
| Modèle et suivi | test_train.py, test_evaluation.py, test_comportement.py, test_explain.py, test_tracking.py, test_monitoring.py |
| API | test_api.py, test_explain_api.py, test_assistant_api.py, test_security.py, test_monitoring.py |
| Client et interface | test_cli.py, test_client.py, test_ui.py |
| RAG et LLM | test_rag.py, test_llm.py, test_answer.py, test_securite_rag.py, test_assistant_api.py |
| Livraison | test_package.py, test_docker.py, test_ci.py, test_model_card.py |

La [fiche du modèle](docs/model_card.md) est renseignée pour la version 1.0.0. L’installation en mode éditable a remplacé MaintAI 0.7.0 par la version 1.0.0. Ruff a validé les dossiers maintai, tests et ui. [Voir la capture 12](docs/installation-ruff.png).

```text
Successfully installed maintai-1.0.0
All checks passed!
```

La commande `python -m pytest` a validé les 133 tests en local, dont ceux de la fiche du modèle et du comportement. Les 27 échecs initiaux sont résolus. Les quatre avertissements n’ont pas bloqué l’exécution. [Voir la capture 13](docs/tests-finaux.png).

```text
133 passed, 4 warnings in 51.32s
```

## 5. Décision · [ADR 009](docs/adr/009-seuil-par-le-cout.md)

Déclencher une alerte dès que la probabilité atteint 0,15. Parmi les 19 seuils testés par pas de 0,05, ce seuil minimise le coût estimé à 17 × 10 000 + 119 × 1 500 = 348 500 DH. À coût égal, le seuil supérieur limite le nombre d’alertes. Si les probabilités étaient parfaitement calibrées, l’équilibre se situerait à 1 500 / 11 500 ≈ 0,1304. Cette valeur ne fait pas partie de la grille.

### Conséquences
Par rapport à 0,30, l’équipe examine 74 alertes supplémentaires. Elle repère 17 pannes de plus et traite 57 fausses alertes de plus. Le gain net estimé atteint 84 500 DH pour 1 000 relevés. Une alerte sur deux reste fausse. Suivre la charge de travail et réviser le seuil si les coûts ou la fréquence des pannes changent. Confirmer le gain sur de nouvelles données, car le même échantillon a servi à choisir le seuil et à le mesurer.


## 6. Questions de compréhension

**1. À exactitude égale, le modèle est-il utile ?** Oui. La référence classe correctement les 864 relevés sans panne et manque les 136 pannes. MaintAI détecte 119 pannes, mais commet 119 fausses alertes. Le nombre de bonnes réponses reste identique. Le coût estimé tombe de 1 360 000 à 348 500 DH, soit 1 011 500 DH économisés.

**2. Pourquoi écarter 0,50 ?** À 0,50, on manque 58 pannes et on déclenche 28 fausses alertes. Le coût atteint 622 000 DH, soit 273 500 DH de plus qu’à 0,15. Le milieu de l’intervalle ne tient pas compte de la différence de coût entre les erreurs.

**3. Pourquoi le calcul change-t-il avec une forêt aléatoire ?** La régression logistique additionne les variables standardisées multipliées par des coefficients fixes, puis ajoute l’intercept. Dans une forêt, la contribution d’une variable dépend du chemin suivi dans chaque arbre et des autres variables. Il faut une méthode adaptée aux arbres, comme TreeSHAP, pour décomposer la prédiction.

**4. Pourquoi un test de comportement peut-il échouer après réentraînement ?** Les fonctions peuvent rester correctes alors que les données ont changé. Par exemple, une sous-représentation des pannes peut faire baisser le rappel. Je comparerais les distributions, la proportion de pannes, les coefficients et la matrice de confusion à seuil identique avant de livrer.

## 7. Rendu Git

Le [dossier de Marwa Khabarate](https://github.com/Mohamed-Saifeddine/Models_AI/tree/main/TP10/Marwa_Khabarate_TP10) regroupe les fichiers modifiés, la fiche du modèle, l’ADR 009 et les captures. Les 133 tests et le contrôle Ruff ont été exécutés en local sur le projet complet. La version 1.0.0 correspond au paquet Python installé.

## 8. Point à approfondir

Comment vérifier sur des relevés réels que le seuil de 0,15 reste rentable si la fréquence des pannes change ou si l’atelier ne peut pas traiter 238 alertes pour 1 000 relevés ?

## Annexe · Captures du terminal

### 1. Activation de l’environnement

![Activation de l’environnement](docs/activation.png)

### 2. Génération des 5 000 relevés

![Génération des 5 000 relevés](docs/donnees.png)

### 3. Entraînement initial à 0,30

![Entraînement initial à 0,30](docs/entrainement-initial.png)

### 4. Suite initiale de tests

![Suite initiale de tests](docs/tests-initiaux.png)

### 5. Détail des tests du sprint 1

![Détail des tests du sprint 1](docs/tests-evaluation.png)

### 6. Résumé des neuf tests du sprint 1

![Résumé des neuf tests du sprint 1](docs/resume-evaluation.png)

### 7. Comparaison des seuils

![Comparaison des seuils](docs/seuils.png)

### 8. Réentraînement au seuil de 0,15

![Résultats du réentraînement au seuil de 0,15](docs/entrainement-seuil-015.png)

### 9. Explication de la prédiction

![Le calcul par contributions et le modèle donnent tous deux 0,9553](docs/explication-modele.png)

### 10. Tests des explications et de l’API

![Six tests du modèle et quatre tests de l’API réussis](docs/tests-explication.png)

### 11. Bilan des dix tests du sprint 2

![Bilan pytest du sprint 2](docs/tests-explication-bilan.png)

### 12. Installation de MaintAI 1.0.0 et contrôle du code

![Installation réussie, contrôle Ruff et début de la collecte des tests](docs/installation-ruff.png)

### 13. Bilan final des tests locaux

![Pytest confirme 133 tests réussis et 4 avertissements en 51,32 secondes](docs/tests-finaux.png)
