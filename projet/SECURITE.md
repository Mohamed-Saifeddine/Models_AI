# Sécurité et confidentialité de la version locale

## Accès au service

Le serveur écoute sur `127.0.0.1`. L’interface et les pages de documentation sont accessibles localement. Les routes sous `/api/` exigent une clé Bearer. Le script de démarrage génère une clé aléatoire si `APP_API_KEY` est absente. Une valeur configurée doit contenir au moins 16 caractères. La clé de lancement reste en mémoire dans l’onglet et le navigateur envoie l’en-tête d’autorisation à chaque requête.

Le contrôle d’accès intervient avant la lecture du corps. Il accepte les hôtes locaux `localhost`, `127.0.0.1` et `[::1]`. Une origine de navigateur présente doit correspondre au serveur et les requêtes marquées comme intersites sont refusées. Les clients locaux sans en-tête Origin peuvent utiliser l’API avec leur clé.

Le bouton **Déconnecter et effacer** réinitialise le formulaire, le lecteur, le rapport et la clé de l’onglet. Pour révoquer une clé partagée, arrêter le serveur, changer `APP_API_KEY` puis redémarrer. Les exports créés par l’utilisateur peuvent contenir des extraits et des images.

## Limitation des requêtes

Le serveur applique deux compteurs distincts par adresse cliente sur une fenêtre glissante de 60 secondes. Les cinq premiers accès sans clé valide reçoivent une réponse 401. Les suivants reçoivent 429 avec le délai `Retry-After`. Une clé valide reste utilisable dans sa propre limite de 60 appels par minute. Le serveur accepte une analyse à la fois. Les autres demandes simultanées d’analyse reçoivent 429.

Les compteurs sont en mémoire, limités à 1 024 adresses récentes et réinitialisés au redémarrage. Les scripts de lancement désactivent la confiance dans les en-têtes de proxy. Les appels locaux partagent généralement la même adresse. Ces limites sont adaptées à un processus local unique.

## Validation des données

| Contrôle | Limite |
|---|---|
| MP4 | 30 Mio et 60 secondes au maximum |
| Miniature | 5 Mio, PNG, JPEG ou WebP statique |
| Formulaire | 35 Mio + 64 Kio, deux fichiers et trois champs (titre, description et langue) |
| JSON | 8 Kio pour les avis, la correction et l’assistant |
| Réception du corps | 60 secondes pour l’ensemble de la réception |

Le serveur contrôle la longueur annoncée, le type du corps puis les octets réellement reçus. Il vérifie aussi le volume des fichiers pendant leur copie. Le dossier temporaire est supprimé à la fin de l’analyse. Les fichiers sont décodés selon leur contenu. Les limites de dimensions et de durée sont appliquées par le pipeline multimédia. Les erreurs de validation JSON renvoient un message générique pour éviter de recopier les valeurs saisies.

Les réponses métier utilisent `Cache-Control: no-store`. L’interface applique une politique limitant les ressources à l’origine du service et bloque l’intégration dans un cadre externe. Le navigateur refuse les redirections des appels API.

## Ollama et modèles locaux

L’assistant documentaire et l’agent de correction partagent le transport `app/ollama.py`. Les destinations HTTP autorisées sont les hôtes locaux et `host.docker.internal` pour Compose. Le transport ignore les proxies et refuse les redirections. Un seul appel génératif peut être actif. La réponse est plafonnée à 64 Kio. L’assistant utilise un délai réseau de 45 secondes et la correction de 30 secondes.

Le RAG transmet le sujet et le résumé de la fiche. La correction peut transmettre le titre ou la description au modèle local. En cas d’indisponibilité, la fiche sourcée ou le conseil manuel reste accessible. La correction proposée est analysée avant présentation. L’utilisateur vérifie le sens et décide de l’appliquer. Les modèles Joblib doivent provenir d’une source de confiance. Les empreintes permettent de vérifier la cohérence avec leurs métadonnées.

## Monitoring et limites de la démonstration

Dans **Monitoring**, ouvrir **Sécurité de la session serveur** pour consulter les accès refusés, les limites atteintes et les corps rejetés. Ces compteurs agrégés sont accessibles via `GET /api/monitoring`. Ils ne contiennent ni clé, ni adresse, ni texte. Les statistiques métier restent dans SQLite.

Le déploiement local utilise une clé partagée. Une installation publique demanderait une configuration dédiée avec HTTPS, contrôle d’identité par utilisateur et quotas partagés entre les processus. Les tests actuels valident les comportements du prototype local.

## Vérification

```powershell
uv sync --locked --group media --group tracking
uv run --no-sync pytest -q
uv run --no-sync dvc status --json
```

Les tests couvrent les accès, l’expiration des limites, le contrôle des hôtes et des origines, le volume réel, le délai de réception, le masquage des données, les appels Ollama et les fonctionnalités de relecture. Les contrôles de sécurité ont été validés dans la suite de tests Python. La version avec audio et montage comporte 40 tests Python et 7 tests JavaScript.

### Vérification Docker et Ollama

Le conteneur de test a atteint l’état healthy. L’utilisateur 10001 exécutait le service avec le système de fichiers en lecture seule et un cache accessible en écriture. L’API a traité le titre de démonstration, produit une proposition de correction et enregistré les compteurs SQLite.

Pendant ce test, Ollama était joignable mais la mémoire disponible était insuffisante pour charger le modèle. L’assistant a affiché la fiche sourcée « examen » en mode documentaire. Après l’arrêt du conteneur et de Docker Desktop, le même sujet a obtenu une réponse en mode génératif local avec la même source. Pour une machine à mémoire limitée, la démonstration du LLM peut donc se faire directement sous Windows.

## Références

- [OWASP – Téléversement de fichiers](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP – Sécurité des API REST](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Starlette – TrustedHostMiddleware](https://www.starlette.io/middleware/#trustedhostmiddleware)
- [Uvicorn – Paramètres du serveur](https://www.uvicorn.org/settings/)
