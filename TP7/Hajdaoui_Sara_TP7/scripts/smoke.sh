#!/usr/bin/env bash
# Test de fumée de l'image (exercice 5) : la lancer comme en production, puis vérifier qu'elle répond.
# Usage : bash scripts/smoke.sh <image> [port]        (dans TP/TP7, avec models/ et data/ présents)
# Code de sortie : 0 si l'image démarre, charge le modèle et prédit ; 1 sinon (le run devient rouge).
set -euo pipefail

IMAGE=${1:-maintai:ci}
PORT=${2:-8000}
URL=http://localhost:$PORT
KEY=smoke-test

cleanup() { docker rm -f maintai-smoke >/dev/null 2>&1 || true; }
fail() { echo "ÉCHEC : $1"; echo "--- journal du conteneur ---"; docker logs maintai-smoke 2>&1 | tail -30; cleanup; exit 1; }
trap cleanup EXIT

# 1. Lancer l'image comme sur le PC de déploiement : modèle et données montés, clé dans l'environnement
docker run -d --name maintai-smoke -p "$PORT:8000" -e MAINTAI_API_KEY=$KEY \
  -v "$PWD/models:/app/models:ro" -v "$PWD/data:/app/data:ro" "$IMAGE" >/dev/null

# 2. Attendre /health (30 s au plus)
for _ in $(seq 30); do
  HEALTH=$(curl -fs "$URL/health" || true)
  [ -n "$HEALTH" ] && break
  [ "$(docker inspect -f '{{.State.Running}}' maintai-smoke)" = true ] || fail "le conteneur s'est arrêté"
  sleep 1
done
[ -n "$HEALTH" ] || fail "/health ne répond pas après 30 s"
echo "GET /health -> $HEALTH"

# 3. Le modèle doit être chargé
echo "$HEALTH" | grep -q '"model_loaded":true' || fail "model_loaded n'est pas true"

# 4. Une vraie prédiction, avec la clé
PRED=$(curl -fs -X POST "$URL/v1/predict" -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"temperature_c": 72.5, "vibration_mm_s": 6.1, "load_pct": 85, "runtime_hours": 15000}') \
  || fail "POST /v1/predict a échoué"
echo "POST /v1/predict -> $PRED"
echo "$PRED" | grep -q '"failure_probability"' || fail "réponse de prédiction inattendue"

echo "Test de fumée réussi : l'image démarre, charge le modèle et prédit."
