# Exercices · Séance 9 · Intégrer, déployer, surveiller

**Nom :** Sara Hajdaoui  ·  Dépôt personnel : https://github.com/Sara-hjd/maintai-tp7  ·  Branche `exos`, dans `TP/TP7`.

> Pour chaque exercice : **(a) Prédiction**, écrite avant d'exécuter ; **(b) Sorties**, collées ; **(c) Écart** entre
> prédiction et mesure, et pourquoi. Machine : macOS, Docker Desktop 29.8, Python 3.11.
> Sur ce PC, les ports 8000 et 8501 sont pris : l'API Docker répond sur **8010**, l'interface sur **8511**
> (fichier `compose.local.yaml`, hors dépôt). La clé API de démonstration est `demo-tp7`.

---

## Prédictions (écrites avant toute exécution)

**Ex. 1.** Chaque variante diffère du `ci.yml` correct par une seule ligne.

| Variante | Ligne fausse | Ce que montrera l'onglet « Actions » | Test de `test_ci.py` qui échouera |
|---|---|---|---|
| A | l. 16 : `working-directory: TP/tp7` (minuscules) | job `test` : checkout et setup-python verts, puis la 1ʳᵉ étape `run` (`pip install`) rouge : dossier `TP/tp7` introuvable (Linux distingue les majuscules) ; étapes suivantes et job `image` *skipped* | `test_workflow_works_in_the_project_folder` |
| B | l. 42 manquante : `needs: test` | les deux jobs démarrent **en même temps** ; tout vert (les tests du sprint 2 passent) | `test_image_is_built_only_after_green_tests` (KeyError `needs`) |
| C | l. 51 : `if: startsWith(github.ref, 'refs/heads/v')` | sur la PR : tout vert, « Publier l'image » *skipped* comme d'habitude | `test_image_is_published_only_for_version_tags_without_a_written_password` |
| D | l. 33 : une **tabulation** avant `- run: python -m pytest` | aucun job : « Invalid workflow file », erreur YAML, le run échoue tout de suite | les 5 tests qui lisent `ci.yml` (erreur YAML `found character '\t'`) ; seul `test_deploy_compose_pulls_the_published_image` passe |

PR d'apparence normale : **B et C** (le run est vert). Le jour d'un tag `v*` : avec **C**, la condition est fausse
(`refs/tags/v0.5.0` ne commence pas par `refs/heads/v`) : l'image **n'est jamais publiée**, sans aucun rouge ; on s'en
aperçoit au déploiement (`manifest unknown`). Avec **B**, le job `image` n'attend pas les tests : une image peut être
**publiée alors que les tests sont rouges**. La plus dangereuse est **B** : elle met en service du code non testé ;
C, au pire, ne publie rien (l'ancienne version continue de tourner).

**Ex. 2.** Entraînement : moyenne 59,8 °C, σ = 10 °C. 50 normaux (moyenne ≈ 59,8) puis k chauds (moyenne ≈ 74,8) :
moyenne reçue ≈ 59,8 + 15k/(50+k), donc **écart(k) = 1,5k / (50+k)**. Alarme si écart > 0,5 ⇔ 1,5k > 25 + 0,5k ⇔ k > 25 :
**k = 26** (k = 25 donne exactement 0,50, et la règle est « > »). Avec 500 normaux : 1,5k > 250 + 0,5k ⇔ **k = 251**.

**Ex. 3.** 200 normaux puis 40 chauds (+15 °C) ; écart ≈ 1,5 × (part de chauds dans la fenêtre) :
tout le journal 40/240 → **0,25** ; `--last 100` 40/100 → **0,60** ; `--last 50` 40/50 → **1,20** ;
`--last 30` (que des chauds) → **1,50**. Classement : 30 > 50 > 100 > tout le journal ; seul « tout le journal » reste sous 0,5.

**Ex. 4.** `tests/test_api.py::test_health` échouera : il compare **toute** la réponse à
`{"status": "ok", "model_loaded": True}` ; un champ de plus rend l'égalité fausse. Après le retour à v0.5.0,
`/health` répond `{"status":"ok","model_loaded":true}`, **sans** `version` : c'est l'ancienne image qui tourne.

**Ex. 5.** Deux erreurs invisibles pour pytest : (1) une commande `CMD` fausse dans le Dockerfile (module mal nommé) ;
(2) une bibliothèque oubliée dans `requirements-docker.txt` (pytest utilise `requirements.txt`, pas celui de l'image).
Avec `maintai.main:app`, pytest restera **vert** (50 passed) ; en CI, le test de fumée échouera à l'attente de `/health`,
car uvicorn s'arrête au démarrage (`Could not import module "maintai.main"`), et l'image ne sera pas publiée.

**Ex. 6.** Le maximum sera **loin** de la moyenne : moyenne ≈ 2 ms, maximum de l'ordre de 10 à 50 ms. La plus lente sera
la **première** prédiction (premiers appels à pandas et scikit-learn, mise en cache, allocations).

**Ex. 7.** La préproduction révèle ce que la CI ne voit pas : (1) l'image publiée réellement téléchargée de ghcr.io
démarre-t-elle avec un vrai `.env` et le vrai modèle monté ? (2) le réseau (port, pare-feu, autre PC) et le comportement
sur des relevés réels (latence, dérive). Les quatre critères passeront. La production n'est **pas** interrompue pendant
les essais (autre machine) ; seulement quelques secondes au moment de la bascule.

**Ex. 8.** Trois explications d'une hausse des alertes la nuit, et le chiffre qui confirmerait chacune :
(1) la machine chauffe vraiment (usure, refroidissement) → la moyenne horaire de `temperature_c` **et** de
`vibration_mm_s` monte ensemble ; (2) le capteur de température dérive ou se décale → seule `temperature_c` monte,
d'un coup (marche) ou en rampe régulière, les autres capteurs restent au niveau du jour ;
(3) la nuit, la machine change de régime (charge plus forte) → `load_pct` moyen plus élevé la nuit.

---
## Exercice 1 · La CI en panne

**(a)** Voir le tableau des prédictions. Pour trouver la ligne fausse : `diff variantes/ci_A.yml variantes/ci_B.yml`
(chaque variante est le `ci.yml` correct avec une seule ligne changée).

**(b)** Chaque variante copiée à la place de `.github/workflows/ci.yml`, puis `python -m pytest tests/test_ci.py` :

```
===== Variante A
E           AssertionError: assert 'TP/tp7' == 'TP/TP7'
FAILED tests/test_ci.py::test_workflow_works_in_the_project_folder - Assertio...
1 failed, 5 passed in 0.05s
===== Variante B
E       KeyError: 'needs'
FAILED tests/test_ci.py::test_image_is_built_only_after_green_tests - KeyErro...
1 failed, 5 passed in 0.05s
===== Variante C
tests/test_ci.py:54: AssertionError        (assert "refs/tags/v" in push["if"])
FAILED tests/test_ci.py::test_image_is_published_only_for_version_tags_without_a_written_password
1 failed, 5 passed in 0.05s
===== Variante D
E       yaml.scanner.ScannerError: while scanning for the next token
E       found character '\t' that cannot start any token
E         in "<unicode string>", line 33, column 1:
FAILED tests/test_ci.py::test_workflow_runs_on_push_and_pull_request - yaml.s...
FAILED tests/test_ci.py::test_workflow_works_in_the_project_folder - yaml.sca...
FAILED tests/test_ci.py::test_workflow_lints_tests_and_builds_the_image - yam...
FAILED tests/test_ci.py::test_image_is_built_only_after_green_tests - yaml.sc...
FAILED tests/test_ci.py::test_image_is_published_only_for_version_tags_without_a_written_password
5 failed, 1 passed in 0.23s
```

**Variante poussée avec une pull request : B** (branche `exo1-variante-B`, à partir de `main`) :
PR https://github.com/Sara-hjd/maintai-tp7/pull/5 , run https://github.com/Sara-hjd/maintai-tp7/actions/runs/49859569489

```
conclusion: failure  2026-12-16T17:28:39Z -> 2026-12-16T17:29:57Z
image  success  début 2026-12-16T17:28:43Z  fin 2026-12-16T17:29:45Z
test   failure  début 2026-12-16T17:28:43Z  fin 2026-12-16T17:29:56Z

X Run python -m pytest
FAILED tests/test_ci.py::test_image_is_built_only_after_green_tests - KeyError: 'needs'
=================== 1 failed, 49 passed, 4 warnings in 9.60s ===================
```

Les deux jobs démarrent **à la même seconde** (17:28:43) ; `image` finit **vert à 17:29:45**, `test` échoue
**11 s plus tard**. Sur un tag `v*`, l'image aurait été publiée avant que le moindre test ait rendu son verdict.
PR fermée sans fusion.

**Écart avec la prédiction :** j'avais prévu un run **vert** pour B. Il est rouge, car la CI lance `pytest`, donc
aussi `tests/test_ci.py`, qui teste le fichier `ci.yml` lui-même : **la CI se vérifie elle-même**. Sans `test_ci.py`,
le run aurait été entièrement vert. Il en va de même pour C (son test échoue dans `pytest`).

**(c)** Les deux PR d'apparence normale sont **B** et **C** : le workflow s'exécute normalement, toutes les étapes
tournent, et l'erreur ne ressort que comme **un test en échec parmi d'autres**, dans `test_ci.py`. Sans ce fichier
de tests, leur run serait entièrement vert, car GitHub exécute `ci.yml` tel quel sans le juger. À l'inverse, A
(étape `pip install` rouge : dossier introuvable) et D (« Invalid workflow file », aucun job) se voient au premier coup d'œil.
- **C** (`refs/heads/v`) : sur une PR, « Publier l'image » est *skipped*, comme avec le bon fichier. Le jour d'un tag,
  `github.ref` vaut `refs/tags/v0.5.0` : la condition est encore fausse et l'étape encore *skipped* : **aucune image n'est publiée**
  (seul `test_ci.py` rend le run rouge ; sans lui, tout serait vert). On le découvre au déploiement (`docker compose up` : `manifest unknown`).
- **B** (sans `needs`) : `test` et `image` démarrent en parallèle. Le jour d'un tag, l'image est **publiée même si
  les tests échouent** : une version cassée part sur ghcr.io avec un tag qui inspire confiance.

**La plus dangereuse un jour de tag : B.** C ne publie rien (la production reste sur l'ancienne version, testée) ;
B publie du code non vérifié. A et D, elles, se voient tout de suite (run rouge ou invalide).

**Écart avec la prédiction (en local) :** aucun. Les quatre lignes et les tests en échec étaient ceux prévus ; pour
D, un seul test survit (`test_deploy_compose_pulls_the_published_image`), car il lit `deploy/compose.yaml` et non `ci.yml`.

---

## Exercice 2 · Combien de relevés chauds pour l'alarme ?

**(a)** μ = 59,8 °C, σ = 10 °C (vérifié : `entraînement : moyenne 59.80  écart-type 10.00`).
Avec 50 normaux (moyenne ≈ μ) et k relevés à +15 °C (moyenne ≈ μ + 15) :

  moyenne reçue = μ + 15k/(50+k)  ⇒  **écart(k) = (15k/(50+k)) / 10 = 1,5k/(50+k)**

Alarme si écart > 0,5 ⇔ 1,5k > 0,5(50+k) ⇔ k > 25 ⇒ **k = 26**.

**(b)** Journal vidé (`rm logs/predictions.jsonl`) avant chaque essai, puis
`simulate --n 50` et `simulate --n k --hotter 15 --seed 2`, puis `drift` :

```
== k=26
26 relevés envoyés à http://localhost:8010 : 7 alertes
76 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  0.52   DÉRIVE
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.     code de sortie : 1
== k=25
25 relevés envoyés à http://localhost:8010 : 12 alertes
75 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  0.49   ok                                                code de sortie : 0
```

**(c) D'où vient l'écart entre formule et mesure ?** La formule suppose que les 50 normaux ont exactement la moyenne
59,8 et les chauds exactement 74,8. En réalité ce sont des **échantillons** :

```
50 normaux seed 1 : moyenne 59.64        (0,16 °C de moins que prévu)
k=25 chauds seed 2 : moyenne 74.91       k=26 : 75.21   (un peu plus que 74,8)
```

Formule : écart(25) = 0,500 et écart(26) = 0,513. Mesure : 0,49 et 0,52 (calcul exact : 0,493 et 0,517). Les deux
erreurs d'échantillonnage se compensent presque : ici le seuil tombe pile sur k = 26. Avec d'autres graines il
pourrait tomber sur 24 ou 28 : le bruit d'une moyenne de n relevés est σ/√n ≈ 10/√50 ≈ 1,4 °C, soit 0,14 σ.

**Avec 500 relevés normaux :** formule 1,5k > 0,5(500+k) ⇒ k > 250 ⇒ **k = 251** ; mesuré (mêmes graines,
mêmes fonctions que `drift`) : **k = 258** (écart 0,502). Écart de 7 relevés, pour la même raison (moyenne de
l'échantillon normal un peu sous 59,8).

**Conclusion.** Sur tout le journal, l'alarme dépend de l'**historique** : plus il y a de relevés normaux anciens,
plus il faut de relevés chauds pour la déclencher (26 après 50 normaux, ~250 après 500). Une machine qui tourne
depuis des mois ne déclenchera jamais l'alarme à temps : il faut comparer une **fenêtre récente** (exercice 3).

---

## Exercice 3 · Une fenêtre récente

Code ajouté dans `maintai/drift.py` :

```python
    p.add_argument("--last", type=int, default=None, metavar="N",
                   help="ne comparer que les N derniers relevés reçus (défaut : tout le journal)")
    ...
    current = load_predictions(settings.predictions_log)
    if args.last:
        current = current.tail(args.last)       # le journal est dans l'ordre d'arrivée
```

Test ajouté dans `tests/test_monitoring.py` :

```python
def test_drift_on_the_last_readings_only(settings_env):
    """200 normaux puis 40 chauds : noyés dans tout le journal, visibles dans les 40 derniers."""
    ...
    assert drift_main() == 0                    # écart ≈ 0,25 sur tout le journal
    assert drift_main(["--last", "40"]) == 1    # écart ≈ 1,5 sur les 40 derniers
```

```
$ python -m pytest -q tests/test_monitoring.py
7 passed in 6.79s
```

**(a) Classement prévu** (écart ≈ 1,5 × part des chauds dans la fenêtre) : `--last 30` (1,50) > `--last 50` (1,20)
> `--last 100` (0,60) > tout le journal (0,25).

**(b) Mesure** (journal vidé, `simulate --n 200`, puis `simulate --n 40 --hotter 15 --seed 2`) :

```
200 relevés envoyés à http://localhost:8010 : 26 alertes
40 relevés envoyés à http://localhost:8010 : 13 alertes
```

| Fenêtre | Relevés | Prévu | Mesuré | Résultat | Code |
|---|---|---|---|---|---|
| tout le journal | 240 | 0,25 | **0,21** | ok | 0 |
| `--last 100` | 100 | 0,60 | **0,59** | DÉRIVE | 1 |
| `--last 50` | 50 | 1,20 | **1,19** | DÉRIVE | 1 |
| `--last 30` | 30 | 1,50 | **1,53** | DÉRIVE | 1 |

Écart avec la prédiction : le classement est exact. L'écart le plus grand est sur tout le journal (0,21 au lieu de
0,25) : les 200 normaux ont une moyenne de 59,26 °C, 0,54 °C sous 59,8 ; ce biais pèse sur 200/240 du journal. Dans
les petites fenêtres il compte moins, et les 40 chauds (moyenne 75,04) donnent même un peu plus que prévu (1,53).

**(c) Une machine qui envoie un relevé par minute.** Je choisirais **N = 60** (la dernière heure), et jamais moins
de 30 (`MIN_ROWS`).
- **Pour une petite fenêtre :** la dérive est vue **vite**. Avec N = 60, une machine 15 °C plus chaude déclenche
  l'alarme en ≈ 20 minutes (il faut que les chauds dépassent 1/3 de la fenêtre) ; sur tout le journal d'un mois
  (43 200 relevés), il faudrait des semaines.
- **Pour une grande fenêtre :** la moyenne est plus **stable** (bruit σ/√N : 0,18 σ pour N = 30, 0,05 σ pour
  N = 500), donc moins de fausses alarmes dues à un pic isolé ou à un cycle normal (démarrage, nuit/jour).
  Une fenêtre d'une journée (1 440) couvre un cycle complet jour/nuit.

Compromis : deux fenêtres, une courte (1 h) pour réagir vite, une longue (24 h) pour confirmer.

---
## Exercice 4 · Quelle version tourne ?

Code : `HealthOut` reçoit `version: str` (`maintai/api/schemas.py`), et `/health` renvoie `version=__version__`
(`maintai/api/main.py`) ; `__version__ = "0.5.2"` dans `maintai/__init__.py`.

**(a)** Prévu : `tests/test_api.py::test_health` échoue, car il compare **toute** la réponse ; après le retour arrière,
`/health` n'a plus de champ `version`.

```
$ python -m pytest -q
E       AssertionError: assert {'status': 'o...ion': '0.5.0'} == {'status': 'o...loaded': True}
E         Left contains 1 more item:
E         {'version': '0.5.0'}
FAILED tests/test_api.py::test_health - AssertionError: assert {'status': 'o....
1 failed, 51 passed in 11.46s
```

Test adapté (le contrat garde ses deux champs, avec un troisième) :

```python
    assert r.json() == {"status": "ok", "model_loaded": True, "version": __version__}
```

**(b)** PR https://github.com/Sara-hjd/maintai-tp7/pull/4 verte, puis tag `v0.5.2` :
`Image publiée : ghcr.io/sara-hjd/maintai:v0.5.2`. Sur le PC de déploiement (`~/maintai-prod`) :

```
--- avant (production en v0.5.0)
MAINTAI_IMAGE=ghcr.io/sara-hjd/maintai:v0.5.0
{"status":"ok","model_loaded":true}
NAME                 IMAGE                             STATUS
maintai-prod-api-1   ghcr.io/sara-hjd/maintai:v0.5.0   Up 21 minutes
maintai-prod-ui-1    ghcr.io/sara-hjd/maintai:v0.5.0   Up 21 minutes
durée : 25.3 s                          (téléchargement de v0.5.2)
--- après déploiement de v0.5.2
MAINTAI_IMAGE=ghcr.io/sara-hjd/maintai:v0.5.2
{"status":"ok","model_loaded":true,"version":"0.5.2"}
NAME                 IMAGE                             STATUS
maintai-prod-api-1   ghcr.io/sara-hjd/maintai:v0.5.2   Up 2 seconds
maintai-prod-ui-1    ghcr.io/sara-hjd/maintai:v0.5.2   Up 2 seconds
durée : 4.4 s                           (v0.5.0 déjà sur le disque)
--- après retour arrière à v0.5.0
MAINTAI_IMAGE=ghcr.io/sara-hjd/maintai:v0.5.0
{"status":"ok","model_loaded":true}
NAME                 IMAGE                             STATUS
maintai-prod-api-1   ghcr.io/sara-hjd/maintai:v0.5.0   Up 3 seconds
maintai-prod-ui-1    ghcr.io/sara-hjd/maintai:v0.5.0   Up 3 seconds
```

**Écart avec la prédiction :** aucun. Après le retour arrière, `/health` n'a plus de `version` : c'est le code de
l'image v0.5.0 qui répond, et il ne connaît pas ce champ. On ne « désinstalle » pas une fonctionnalité, on remet
l'ancienne image. Paradoxe : c'est justement quand on revient en arrière que `version` manque. L'absence du champ
signifie donc « 0.5.1 ou plus ancienne », et `docker compose ps` reste la source sûre.

**(c) Fallait-il changer le test ou renoncer au champ ?** Changer le test. **Ajouter** un champ ne casse aucun
client : un client JSON lit les clés dont il a besoin et ignore les autres. Le test était trop strict : il figeait la
réponse entière, au lieu du contrat dont les clients dépendent. Le nouveau test garde les deux champs historiques,
avec les mêmes valeurs.

**Si l'on avait renommé `status`** (par exemple en `state`), le client exposé au **TP3** serait cassé :
`maintai/client.py` (la classe `MaintaiClient`, importée par l'interface Streamlit et par `simulate`) offre
`health()`, qui renvoie la réponse de `/health` telle quelle : tout code qui fait `client.health()["status"]`
lèverait `KeyError`. Le client web
du **TP2** (`web/index.html`), lui, n'appelle que `/v1/predict` : il ne serait pas touché. Vérifié dans le code
(`grep`) : aujourd'hui, seul notre `scripts/smoke.sh` lit `/health`, et il lit `model_loaded`. Il faut donc un test
qui **fixe le contrat** (`status`, `model_loaded`) plutôt que la réponse entière. Ajouter est compatible ; renommer ou
supprimer ne l'est pas, et demanderait une nouvelle version de l'API (`/v2`) ou une période où les deux noms coexistent.

---

## Exercice 5 · Un test de fumée pour l'image

Script `scripts/smoke.sh` (lancer l'image comme en production, attendre `/health`, vérifier `model_loaded: true`,
envoyer une prédiction avec la clé), appelé dans le job `image` de `.github/workflows/ci.yml`, **avant** la publication :

```yaml
      - run: docker build -t maintai:ci .
      - uses: actions/download-artifact@v8     # le modèle produit par le job test (models/, data/)
        with:
          name: maintai-modele
          path: TP/TP7
      - name: Test de fumée de l'image
        run: bash scripts/smoke.sh maintai:ci   # lancer l'image, /health, model_loaded, une prédiction
      - name: Publier l'image (tags v* seulement)
```

**(a) Deux erreurs qui laisseraient les 50 tests verts mais l'image en panne :**
1. une **commande `CMD` fausse** dans le Dockerfile (module mal nommé, mauvais port) : aucun test ne lance cette
   commande, `test_docker.py` ne vérifie que la présence de `0.0.0.0` et `8000` ;
2. une **bibliothèque oubliée ou de mauvaise version** dans `requirements-docker.txt` (par exemple `uvicorn` absent) :
   pytest tourne avec `requirements.txt`, pas avec les bibliothèques de l'image.
   (Autres cas : un dossier oublié dans un `COPY`, un `.dockerignore` qui exclut du code, une variable `ENV` fausse,
   comme `MAINTAI_MODELS_DIR`, qui donnerait `model_loaded: false`.)

**(b)** Image correcte, en local puis sur GitHub (PR #4, run 49855874583) :

```
GET /health -> {"status":"ok","model_loaded":true,"version":"0.5.2"}
POST /v1/predict -> {"failure_probability":0.9553,"alert":true,"threshold":0.3,"model_version":"2026-12-16T17:12:25Z"}
Test de fumée réussi : l'image démarre, charge le modèle et prédit.
```

Puis `maintai.api.main:app` remplacé par `maintai.main:app` dans le Dockerfile. En local :

```
$ python -m pytest -q
52 passed in 11.63s
$ bash scripts/smoke.sh maintai:casse 8020
ÉCHEC : le conteneur s'est arrêté
--- journal du conteneur ---
ERROR:    Error loading ASGI app. Could not import module "maintai.main".
```

Push (run https://github.com/Sara-hjd/maintai-tp7/actions/runs/49856502928) :

```
✓ test in 1m29s                 ======= 52 passed, 4 warnings in 14.76s =======
X image in 1m5s
  ✓ Run docker build -t maintai:ci .
  ✓ Run actions/download-artifact@v8
  X Test de fumée de l'image     ÉCHEC : le conteneur s'est arrêté
                                 ERROR: Error loading ASGI app. Could not import module "maintai.main".
  - Publier l'image (tags v* seulement)
```

Le commit cassé a été annulé (`git revert`), le run est redevenu vert.

**Incident réel pendant l'exercice.** Par erreur, le tag `v0.5.2` a d'abord été posé **sur le commit cassé**
(run 49857184110). Résultat : `test` vert, **test de fumée rouge**, publication *skipped* ; ghcr.io ne contenait que
`{"tags":["v0.5.0","v0.5.1"]}`. **Le test de fumée a empêché la publication d'une image en panne.** Sans lui, le run
aurait été vert et `v0.5.2` aurait été déployable. Le tag a été supprimé puis reposé sur le commit corrigé.

**Écart avec la prédiction :** aucun. pytest reste vert, l'image meurt au démarrage, et seul le test de fumée le voit.

**(c) Pourquoi pytest ne voit-il rien ?** pytest importe `maintai.api.main` **directement en Python** (`TestClient(app)`) :
il teste le code, pas l'image. La ligne `CMD` du Dockerfile n'est exécutée que par `docker run`, et aucun test ne lance
l'image (`test_docker.py` lit le Dockerfile comme du texte). L'erreur est dans l'**emballage**, pas dans le code.

**Que coûte l'étape ?** ≈ 2,5 s en local ; sur GitHub, le job `image` passe de **53 s à 1 min 06 s** (≈ 13 s :
téléchargement de l'artefact, démarrage du conteneur, deux requêtes). Le job tourne en plus sur chaque PR.

**Cela vaut-il la peine ?** Oui : 13 s par run, contre une image en panne publiée sous un tag de version, découverte
seulement au déploiement chez quelqu'un d'autre. Elle l'a prouvé ici en bloquant une `v0.5.2` cassée. C'est la seule
étape qui vérifie que **ce qu'on publie** fonctionne, et pas seulement le code dont l'image est faite.

---

## Exercice 6 · La requête la plus lente

Code ajouté dans `maintai/monitoring.py` (`RequestStats`) :

```python
        self.max_ms = 0.0            # la requête la plus lente depuis le démarrage
    ...
        self.max_ms = max(self.max_ms, ms)
    ...
            "max_latency_ms": round(self.max_ms, 1),
```

Test ajouté dans `tests/test_monitoring.py` :

```python
def test_stats_report_the_slowest_request():
    stats = RequestStats()
    for ms in (2, 3, 40, 2.5):
        stats.record(200, ms)
    summary = stats.summary()
    assert summary["mean_latency_ms"] == 11.9   # (2 + 3 + 40 + 2,5) / 4 = 11,875
    assert summary["max_latency_ms"] == 40.0
```

```
$ python -m pytest -q
52 passed in 12.11s
```

**(a)** Prévu : maximum **loin** de la moyenne (≈ 2 ms de moyenne, 10 à 50 ms de maximum) ; la plus lente sera la
**première** prédiction.

**(b)** Image reconstruite (`docker compose up -d --build`, compteurs remis à zéro), puis `simulate --n 100` et `/stats` :

```
100 relevés envoyés à http://localhost:8010 : 9 alertes
{"requests":100,"errors":0,"mean_latency_ms":2.0,"max_latency_ms":12.3,"by_status":{"200":100}}
```

Les trois premières lignes de `docker compose logs api` :

```
api-1  | 2026-12-16 16:41:54,935 INFO POST /v1/predict 200 12.3 ms     <- la 1re prédiction : la plus lente
api-1  | 2026-12-16 16:41:54,939 INFO POST /v1/predict 200 2.7 ms
api-1  | 2026-12-16 16:41:54,943 INFO POST /v1/predict 200 2.3 ms
```

Calculé sur les 100 lignes du journal : médiane 1,8 ms, **p95 2,5 ms**, moyenne 2,0 ms, maximum 12,3 ms ; les quatre
suivantes ne dépassent pas 3,1 ms.

**Écart avec la prédiction :** le sens est bon (maximum = 6 fois la moyenne, et c'est bien la 1ʳᵉ requête), mais le
maximum est plus petit que prévu (12 ms et non 40). La première prédiction paie l'« échauffement » : premier appel à
pandas et à scikit-learn, premières allocations, imports paresseux. Ensuite tout est en mémoire.

**(c)** Le chiffre qui montre « parfois c'est lent » est **`max_latency_ms`** : la moyenne (2,0 ms) **cache** un pic,
car 99 requêtes rapides l'écrasent (12,3 ms ne pèse que 0,1 ms dans la moyenne).

Mais le maximum n'est qu'**une** requête : un seul incident (démarrage, pause du ramasse-miettes) le fixe pour
toujours, et il ne redescend jamais. On préfère un **centile** : p95 = 2,5 ms veut dire « 95 % des requêtes prennent
moins de 2,5 ms ». Il décrit ce que vit un utilisateur typique, sans dépendre d'un seul cas extrême.

Pour le calculer, il faut **garder les durées elles-mêmes** (au moins les N dernières, ou un histogramme par
tranches), pas seulement leur somme et leur maximum : un centile ne se calcule pas à partir d'une moyenne.
`RequestStats` ne garde aujourd'hui que `total_ms` et `max_ms`.

---
## Exercice 7 · Préproduction, puis production

Travail individuel : les trois PC sont **simulés sur un seul Mac**, avec trois rôles bien séparés.

| Rôle | Dossier | Image | Adresse |
|---|---|---|---|
| production | `~/maintai-prod` | `v0.5.0` | `http://192.168.173.118:8020` |
| préproduction | `~/maintai-preprod` (même `compose.yaml`, même modèle, autre clé) | `v0.5.2` | `http://192.168.173.118:8030` |
| vérification | le terminal, par l'adresse réseau (pas `localhost`) | — | — |

Une sonde interroge `GET /health` de la **production** toutes les 0,2 s pendant toute la recette et la bascule.

**(a) Deux problèmes que la préproduction révèle et que la CI ne voit pas** (rencontrés aujourd'hui) :
1. **L'architecture de la machine.** La CI construit et teste l'image sur Linux **amd64**. Sur ce Mac **ARM**,
   `docker compose up` a échoué : `no matching manifest for linux/arm64/v8 in the manifest list entries`. Il a fallu
   `platform: linux/amd64` (émulation, plus lente : 71 s pour installer v0.5.1).
2. **L'environnement réel de la machine.** Les ports 8000 et 8501 étaient **déjà pris** par d'autres programmes, et
   l'accès dépend du `.env` (image, clé), du modèle copié à côté de `compose.yaml` et du réseau (adresse IP, pare-feu).
   La CI tourne sur une machine neuve où rien de cela n'existe.

**(b) Quatre critères mesurables, appliqués à la préproduction depuis le PC de vérification :**

| # | Commande | Résultat attendu | Résultat obtenu | ✓ |
|---|---|---|---|---|
| C1 | `curl http://IP:8030/health` | `status ok`, `model_loaded true`, `version 0.5.2` | `{"status":"ok","model_loaded":true,"version":"0.5.2"}` | ✓ |
| C2 | `POST /v1/predict` relevé à risque (85 °C, 9 mm/s, 95 %, 19 000 h), avec et sans clé | HTTP 200 et `alert: true` ; sans clé HTTP 401 | `{"failure_probability":0.9998,"alert":true,...}` [200] ; sans clé : 401 | ✓ |
| C3 | `simulate --url http://IP:8030 --n 200`, puis `/stats` | `errors: 0`, `mean_latency_ms < 20`, `max_latency_ms < 200` | `{"requests":204,"errors":0,"mean_latency_ms":4.3,"max_latency_ms":88.3,"by_status":{"200":203,"401":1}}` | ✓ |
| C4 | `docker compose exec api python -m maintai.drift --last 100` (relevés normaux) | « Pas de dérive », code 0 (pas de fausse alarme) | écarts 0,05 / 0,01 / 0,13 / 0,12, « Pas de dérive. », code 0 | ✓ |

**Décision : GO.** Les quatre critères passent : la production passe en v0.5.2 (`MAINTAI_IMAGE=...:v0.5.2`,
`docker compose up -d` dans `~/maintai-prod`) :

```
bascule: 17:31:01
répond: 17:31:06
{"status":"ok","model_loaded":true,"version":"0.5.2"}
maintai-prod-api-1   ghcr.io/sara-hjd/maintai:v0.5.2   Up 6 seconds
```

**(c) La production a-t-elle été interrompue ?** Sonde sur la production (une requête toutes les 0,2 s) :

```
sonde : 90 ok, 20 échecs
pendant la recette de la préproduction (17:30:44 -> 17:31:01,9) : 0 échec
pendant la bascule : 20 échecs consécutifs, de 17:31:02,1 à 17:31:06,4   -> coupure ≈ 4,5 s
```

Les essais en préproduction **n'ont pas touché** la production (autre « machine », autre port). La seule
interruption est la **bascule** : `docker compose up -d` arrête l'ancien conteneur avant de démarrer le nouveau, soit
environ 4,5 s sans réponse. Pour l'éviter, il faudrait deux instances derrière un répartiteur (bascule bleu/vert).

**Écart avec la prédiction :** j'avais prévu « les quatre critères passeront », ce qui est confirmé, et « 1 à 2 s de
coupure » : il y en a eu **4,5 s**, à cause du démarrage de l'API sous émulation amd64 et du chargement du modèle.

**Si le passage en production devenait automatique, ce serait quel « CD » ?** Le **déploiement continu**
(*continuous deployment*) : chaque version qui passe la CI **et** les critères de préproduction part en production
sans action humaine. Aujourd'hui, nous faisons de la **livraison continue** (*continuous delivery*) : la CI produit à
chaque tag une image prête à déployer, mais un humain décide (GO) et modifie le `.env`.

---

## Exercice 8 · Enquête sur un incident

`data/incident.jsonl` : 300 prédictions d'une machine, un relevé toutes les 5 minutes, du 24/11 6 h au 25/11 7 h (UTC).

**(a) Trois explications possibles, et le chiffre qui confirmerait chacune** (écrites avant l'analyse) :

| Explication | Chiffre qui la confirmerait |
|---|---|
| 1. La machine s'use ou chauffe vraiment | plusieurs capteurs montent **ensemble** (température *et* vibration), progressivement |
| 2. Un capteur dérive, se décale ou se desserre | **un seul** capteur change, d'un coup (marche) ou en rampe régulière ; les autres restent au niveau du jour |
| 3. La nuit, la machine change de régime | `load_pct` moyen plus élevé la nuit ; les relevés sont normaux pour ce régime mais rares à l'entraînement |

**(b) `drift`** (journal copié dans un dossier, `MAINTAI_LOG_DIR` pointé dessus) :

```
== drift
300 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  0.04   ok
  vibration_mm_s   écart  0.66   DÉRIVE
  load_pct         écart  0.00   ok
  runtime_hours    écart  0.00   ok
Dérive sur : vibration_mm_s. Vérifiez les capteurs, puis réentraînez si besoin.          code : 1
== drift --last 100           (les 8 dernières heures)
  vibration_mm_s   écart  1.60   DÉRIVE      (température 0.05, charge 0.07, heures 0.10)
== drift --last 36            (les 3 dernières heures)
  vibration_mm_s   écart  1.87   DÉRIVE      (température 0.05, charge 0.09, heures 0.13)
```

Avec pandas, `python scripts/incident.py` (`resample("1h", on="time")`) ; entraînement : vibration 3,00 ± 2,13 mm/s,
température 59,8 ± 10, charge 60,4 :

```
           n  temperature_c  vibration_mm_s  load_pct  runtime_hours  proba  alertes_pct
24 06:00  12          61.79            2.69     55.75       12373.83   0.14     17.0
24 07:00  12          59.27            3.32     63.27       12304.92   0.17     17.0
24 08:00  12          55.74            3.00     70.76       10031.92   0.12     17.0
24 09:00  12          58.23            3.51     51.41        8210.25   0.09      8.0
24 10:00  12          62.04            2.79     64.55        9217.17   0.15     17.0
24 11:00  12          61.42            2.87     61.88        8796.92   0.15     17.0
24 12:00  12          62.29            3.25     64.24        9312.75   0.13      8.0
24 13:00  12          61.84            2.66     61.08        8942.25   0.15     17.0
24 14:00  12          58.69            2.61     52.62        8790.25   0.10      8.0
24 15:00  12          62.42            2.77     58.12       11071.17   0.11      8.0
24 16:00  12          58.08            2.64     67.12        9112.08   0.10     17.0
24 17:00  12          61.10            2.02     47.06       12415.33   0.09     17.0
24 18:00  12          59.85            3.78     50.90        8944.92   0.13     17.0
24 19:00  12          63.79            3.73     55.55       10442.83   0.16     17.0
24 20:00  12          60.29            4.08     67.51        7847.33   0.26     33.0
24 21:00  12          56.42            6.59     66.00        7377.50   0.40     50.0
24 22:00  12          59.81            6.36     60.29        7936.75   0.44     58.0
24 23:00  12          61.08            6.25     64.40       11549.83   0.46     50.0
25 00:00  12          57.52            5.56     68.89       10108.00   0.32     33.0
25 01:00  12          59.50            5.82     58.45       11706.17   0.36     50.0
25 02:00  12          61.75            6.57     67.99       10230.25   0.54     58.0
25 03:00  12          64.64            6.09     57.20       10653.92   0.40     50.0
25 04:00  12          58.48            7.05     55.38       10126.75   0.55     67.0
25 05:00  12          62.28            6.27     54.03       10378.58   0.39     42.0
25 06:00  12          57.12            7.62     65.52       11667.42   0.56     67.0

avant 20 h : n=168  vibration moy 2.97 σ 1.87 min 0.20  | température 60.47  charge 58.88  | alertes 14% (24)
après 21 h : n=120  vibration moy 6.42 σ 2.64 min 3.25  | température 59.86  charge 61.82  | alertes 52% (63)
```

« Beaucoup d'alertes cette nuit » est exact : **67 des 91 alertes** tombent après 20 h ; la part d'alertes passe de
8–17 % par heure le jour à **33–67 %** la nuit (52 % en moyenne après 21 h, contre 14 % avant 20 h).

**Écart avec la prédiction.** J'attendais une dérive de **température** (comme aux exercices 2–3) : c'est la
**vibration** qui dérive (écart 0,66 sur la journée, 1,87 sur les 3 dernières heures). La température reste à
0,04 σ : l'explication 1 « elle chauffe » tombe. La charge reste à 59–62 % jour et nuit : l'explication 3 tombe.

**(c) Usure de la machine ou capteur ?** Les chiffres désignent d'abord le **capteur de vibration** :
- **Forme du changement :** une **marche**, pas une rampe. La vibration reste vers 3 mm/s toute la journée, bascule
  entre 20 h et 21 h, puis reste à un **plateau** vers 6–6,5 mm/s (moyennes sur 3 h : 6,40 ; 5,98 ; 6,47). Une usure
  (roulement, désalignement) progresse sur des jours ou des semaines. De plus, toute la distribution est **décalée**
  d'environ +3,4 mm/s : le minimum passe de 0,20 à 3,25 et la moyenne de 2,97 à 6,42, l'écart-type change peu. On
  dirait un **décalage d'offset**, typique d'un capteur desserré, déplacé ou mal recalibré.
- **Autres capteurs :** une vraie hausse de vibration d'origine mécanique s'accompagne de frottements, donc de
  **chaleur**. Or la température reste à 59,9 °C (60,5 le jour) et la charge ne change pas. La machine ne travaille
  ni plus fort ni plus chaud : seul ce capteur a changé.

Le modèle, lui, fait son travail : avec +3,4 mm/s sur chaque relevé, la probabilité de panne monte (0,13 → 0,45 en
moyenne) et les alertes suivent. Le problème est **en amont du modèle**, pas dans le modèle. Point à surveiller : la
dernière heure (7,62 mm/s) est la plus haute ; si la hausse continue, l'hypothèse mécanique revient.

**Note pour la maintenance (cinq lignes)**

> Machine X, nuit du 24 au 25/11 : 67 des 91 alertes de la journée sont tombées après 20 h (jusqu'à 67 % des relevés par heure).
> Cause probable : le **capteur de vibration**, dont toutes les mesures sont décalées d'environ +3,4 mm/s depuis 20–21 h (marche brusque, puis plateau).
> La température (≈ 60 °C) et la charge (≈ 60 %) sont restées normales : rien n'indique une surchauffe ni une surcharge.
> À faire : vérifier la fixation et l'étalonnage du capteur, le comparer à une mesure portable ; si l'écart se confirme, le refixer ou le remplacer.
> Si la vibration est confirmée par la mesure portable, inspecter roulements et alignement. Ne pas réentraîner le modèle sur ces données.

---
