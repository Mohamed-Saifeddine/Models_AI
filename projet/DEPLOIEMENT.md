# Déploiement et exploitation

## Démarrage Docker

Depuis le dossier du projet, démarrer Docker Desktop ou Docker Engine. Sous Windows, lancer Ollama et vérifier que `ollama list` contient `qwen2.5:1.5b`. Si nécessaire, le télécharger avec `ollama pull qwen2.5:1.5b`. Exécuter ensuite dans PowerShell :

```powershell
$env:APP_API_KEY = [guid]::NewGuid().ToString('N')
Write-Host "Clé à saisir dans l’interface $env:APP_API_KEY"
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/health
```

L’application écoute sur `127.0.0.1:8000`. Compose contacte Ollama sur la machine hôte via `host.docker.internal:11434`, sans publier de port Ollama supplémentaire. Le modèle par défaut est `qwen2.5:1.5b`. Définir `OLLAMA_MODEL` pour choisir un autre modèle installé. Quand Ollama répond, l’interface indique le mode génératif local. En cas d’indisponibilité, elle affiche la fiche documentaire et sa source. Définir `APP_PORT` si ce port est occupé. Pour conserver la même clé entre terminaux, utiliser un fichier local `.env` exclu du dépôt. Le volume Docker dédié contient les caches de modèles. Les fichiers déposés passent par un répertoire temporaire et sont supprimés à la fin du traitement.

Sur les machines à mémoire limitée, le mode APP_LOW_MEMORY libère les modèles entre les traitements. Il est actif sur Windows et dans Compose par défaut. Définir APP_LOW_MEMORY=0 permet de les garder en mémoire lorsque les ressources suffisent. Si Whisper Small manque de mémoire, Whisper Base entre en service. Le rapport précise la variante utilisée. APP_WHISPER_MODEL=base permet de choisir directement le modèle Base sur une machine limitée. Sur Windows, les évaluations multimédias utilisent par défaut un processus séparé par clip. APP_EVALUATION_ISOLATED=0 permet de réutiliser les modèles dans un seul processus si la mémoire suffit.

## Vérifier et arrêter

```powershell
$headers = @{ Authorization = "Bearer $env:APP_API_KEY" }
Invoke-RestMethod http://127.0.0.1:8000/api/monitoring -Headers $headers
docker compose logs --tail 30 revue
docker compose down
```

Vérifier au premier démarrage un titre seul, puis une miniature et un MP4. Si un contrôle est indisponible, consulter les journaux et vérifier l’accès au dépôt de poids des modèles. Les compteurs couvrent les analyses terminées, partielles, les alertes par catégorie, les avis et la latence médiane sur les 100 dernières analyses. Les compteurs sont stockés dans SQLite. Ils restent disponibles après redémarrage. Le tableau de monitoring compare les taux d’alertes des deux dernières fenêtres de 20 analyses et signale les écarts de 25 points ou plus. Dans Docker le fichier se trouve dans le volume modeles. En local il se trouve dans stockage/monitoring.sqlite3. Examiner les variations, annoter de nouveaux cas, puis lancer le réentraînement et l’évaluation avant de déployer les nouveaux poids.

Pour une installation au-delà de la machine locale, prévoir un proxy HTTPS avec limite de requête de 36 Mio, une temporisation adaptée aux vidéos, une limitation du débit et des identifiants individuels si plusieurs équipes utilisent la même instance. La configuration fournie utilise une clé partagée pour une démonstration locale. La politique de conservation des exports relève de l’équipe qui les génère.


## Vérifications de la version du 18 décembre

La configuration Compose a été validée avec docker compose config. Le moteur Docker Desktop était arrêté lors de ce contrôle. Pour les évaluations de calibration sur une machine à mémoire limitée, définir APP_WHISPER_MODEL=base et utiliser APP_EVALUATION_ISOLATED=1 sous Windows.
