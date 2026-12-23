"""Client de mesure pour un serveur de classe autorisé, sans modification réseau."""
import argparse
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from maintai.llm import extraire_incident, ollama_incident


def essai(numero):
    sorties = []
    for i, message in enumerate(Path("messages.txt").read_text(encoding="utf8").splitlines(), 1):
        debut = time.perf_counter()
        try:
            resultat = extraire_incident(message, ollama_incident).model_dump_json()
        except (ValueError, RuntimeError) as exc:
            resultat = str(exc)
        sorties.append((numero, i, round(time.perf_counter()-debut, 2), resultat))
    return sorties


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--clients", type=int, choices=[1, 3], default=1)
    args = parser.parse_args()
    if not os.getenv("MAINTAI_LLM_URL"):
        parser.error("Définir MAINTAI_LLM_URL pour la session de mesure.")
    with ThreadPoolExecutor(max_workers=args.clients) as pool:
        for serie in pool.map(essai, range(1, args.clients+1)):
            for ligne in serie:
                print(*ligne, sep=" | ")
