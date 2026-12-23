"""Reconstruit cinq index, mesure les rangs et conserve les passages pour l'analyse."""

import json
import re
import time
from pathlib import Path

from maintai.config import get_settings
from maintai.rag.evaluate import charger_questions, est_trouve
from maintai.rag.index import (
    Index,
    chercher,
    construire_index,
    normaliser,
    ollama_embed,
)


def mots(texte):
    return set(re.findall(r"[^\W\d_]{4,}", texte.casefold()))


def chercher_mots(question, morceaux, k):
    cles = mots(question)
    scores = [dict(m, score=len(cles & mots(m["texte"]))) for m in morceaux]
    return sorted(scores, key=lambda m: -m["score"])[: max(0, k)]


def titrer(morceaux, dossier):
    for m in morceaux:
        titre = (
            (dossier / m["source"])
            .read_text(encoding="utf8")
            .splitlines()[0]
            .lstrip("# ")
            .strip()
        )
        texte = m["texte"].lstrip("# ")
        m["texte"] = texte if texte.startswith(titre) else titre + " — " + texte


def mesurer():
    s = get_settings()
    questions = charger_questions()
    pieges = [
        "Quelle est la nouvelle référence du filtre de retour des presses ?",
        "Quelles machines peuvent fonctionner sans entretien ?",
    ]
    textes = [q["question"] for q in questions] + pieges
    vecteurs = dict(zip(textes, ollama_embed(textes)))

    def cache(liste):
        return [vecteurs[t] for t in liste]

    def par_lots(liste):
        import numpy as np

        return np.vstack(
            [ollama_embed(liste[i : i + 12]) for i in range(0, len(liste), 12)]
        )

    for taille, chev, titre in [
        (60, 15, False),
        (30, 10, False),
        (150, 30, False),
        (30, 10, True),
        (60, 15, True),
    ]:
        debut = time.perf_counter()
        if titre:
            morceaux = [
                json.loads(l)
                for l in Path(f"mesures/{taille}.jsonl")
                .read_text(encoding="utf8")
                .splitlines()
            ]
            titrer(morceaux, s.corpus_dir)
            index = Index(
                morceaux, normaliser(par_lots([m["texte"] for m in morceaux]))
            )
        else:
            index = construire_index(s.corpus_dir, par_lots, taille, chev)
        nom = str(taille) + ("-titre" if titre else "")
        dossier = Path("mesures")
        dossier.mkdir(exist_ok=True)
        index.enregistrer(s.index_dir)
        duree = round(time.perf_counter() - debut, 2)
        (dossier / f"{nom}.jsonl").write_bytes(
            (s.index_dir / "morceaux.jsonl").read_bytes()
        )
        print(nom, len(index.morceaux), "morceaux", duree, "s", flush=True)
        for methode in ["sens"] if titre else ["sens", "mots"]:
            resultats = [
                chercher(t, index, cache)
                if methode == "sens"
                else chercher_mots(t, index.morceaux, 3)
                for t in textes
            ]
            rangs = [
                next((i for i, r in enumerate(rs, 1) if est_trouve(q, [r])), 0)
                for q, rs in zip(questions, resultats)
            ]
            bilan = {
                "nom": nom,
                "methode": methode,
                "secondes": duree,
                "n": len(index.morceaux),
                "rangs": rangs,
                "resultats": resultats,
                "pieges": pieges,
            }
            (dossier / f"{nom}-{methode}.json").write_text(
                json.dumps(bilan, ensure_ascii=False, indent=2), encoding="utf8"
            )
            print(
                methode,
                "hit@1",
                rangs.count(1),
                "hit@3",
                sum(bool(r) for r in rangs),
                "sur",
                len(questions),
                "rangs (0 = échec)",
                rangs,
                flush=True,
            )


if __name__ == "__main__":
    mesurer()
