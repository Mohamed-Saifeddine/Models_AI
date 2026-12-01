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

## Vérifier et arrêter

```powershell
$headers = @{ Authorization = "Bearer $env:APP_API_KEY" }
Invoke-RestMethod http://127.0.0.1:8000/api/monitoring -Headers $headers
docker compose logs --tail 30 revue
docker compose down
```

Vérifier au premier démarrage un titre seul, puis une miniature et un MP4. Si un contrôle est indisponible, consulter les journaux et vérifier l’accès au dépôt de poids des modèles. Les compteurs couvrent les analyses terminées, partielles, les alertes par catégorie, les avis et la latence médiane sur les 100 dernières analyses. Ils sont agrégés en mémoire et repartent à zéro au redémarrage. Examiner le taux d’alertes écartées par catégorie par période, puis revoir le jeu d’exemples et les seuils en cas de variation.

Pour une installation au-delà de la machine locale, prévoir un proxy HTTPS avec limite de requête de 36 Mio, une temporisation adaptée aux vidéos, une limitation du débit et des identifiants individuels si plusieurs équipes utilisent la même instance. La configuration fournie utilise une clé partagée pour une démonstration locale. La politique de conservation des exports relève de l’équipe qui les génère.
