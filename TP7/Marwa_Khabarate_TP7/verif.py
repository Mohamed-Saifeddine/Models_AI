"""Vérifie une API MaintAI et analyse le journal de prédictions qu'elle écrit.

Lancer sur la machine qui héberge l'API, avec le même MAINTAI_LOG_DIR.
Codes de sortie : 0 sans dérive, 1 avec dérive, 2 si la vérification échoue.
"""
import argparse
import json
import os

import httpx

from maintai.client import APIError
from maintai.config import get_settings
from maintai.drift import MIN_ROWS, load_predictions, positive_count
from maintai.drift import main as check_drift
from maintai.simulate import main as simulate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.getenv("MAINTAI_API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--n", type=positive_count, default=50)
    parser.add_argument("--hotter", type=float, default=0)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--last", type=positive_count)
    args = parser.parse_args()
    if args.last is not None and args.last < MIN_ROWS:
        parser.error(f"--last doit être au moins égal à {MIN_ROWS} pour ce contrôle.")

    log = get_settings().predictions_log
    try:
        with httpx.Client(base_url=args.url, timeout=15) as client:
            health = client.get("/health").raise_for_status().json()
            print("GET /health", json.dumps(health), flush=True)
            if health.get("status") != "ok" or health.get("model_loaded") is not True:
                raise ValueError("le modèle doit être chargé")
            before = client.get("/stats").raise_for_status().json()
            logged_before = len(load_predictions(log))
            simulate([
                "--url", args.url,
                "--n", str(args.n),
                "--hotter", str(args.hotter),
                "--seed", str(args.seed),
            ])
            after = client.get("/stats").raise_for_status().json()
            print("GET /stats", json.dumps(after), flush=True)
            if after["requests"] - before["requests"] < args.n + 1:
                raise ValueError("les compteurs du middleware ne progressent pas comme attendu")
            if after["errors"] != before["errors"]:
                raise ValueError("une erreur 5xx est survenue pendant le contrôle")

        logged = len(load_predictions(log))
        if logged - logged_before < args.n:
            raise ValueError(f"les prédictions n'apparaissent pas dans {log}")
        if logged < MIN_ROWS:
            raise ValueError(f"dérive non évaluée avec moins de {MIN_ROWS} relevés")
        drift_args = [] if args.last is None else ["--last", str(args.last)]
        print("python -m maintai.drift", *drift_args, flush=True)
        code = check_drift(drift_args)
        print(f"Code de sortie de drift.py · {code}")
        return code
    except (httpx.HTTPError, APIError, KeyError, OSError, ValueError) as error:
        print(f"Échec de la vérification · {error}", flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

