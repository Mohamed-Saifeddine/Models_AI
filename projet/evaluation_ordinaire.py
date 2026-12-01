"""Compare les alertes visuelles avec et sans prise en compte des scènes ordinaires."""
import argparse
import json
from pathlib import Path

from app import media
from evaluation_sport import metrics

ROOT = Path(__file__).resolve().parent


def load_manifest(lot):
    return json.loads((lot / "manifest.json").read_text(encoding="utf-8"))


def analyze(lot, row):
    frames, _, _ = media.video_frames(lot / "medias" / (row["id"] + ".mp4"))
    scores = media.vision_score_triplets([image for _, image in frames])
    previous, current = [], []
    for (second, _), (_, sport_score, ordinary_score) in zip(frames, scores, strict=True):
        if sport_score >= media.VISION_THRESHOLD:
            previous.append(second)
        if ordinary_score >= media.VISION_THRESHOLD:
            current.append(second)
    return {
        "id": row["id"], "source": row["source"], "classe": row["label"],
        "avant": previous, "apres": current, "images_analysees": len(frames),
    }


def summarize(rows, decision):
    summary = metrics(rows, decision)
    ordinary = [row for row in rows if row["classe"] == "ordinaire"]
    summary["clips_ordinaires"] = len(ordinary)
    summary["fausses_alertes_ordinaires"] = sum(bool(row[decision]) for row in ordinary)
    return summary


def evaluate():
    old_lot, new_lot = ROOT / "validation_sport", ROOT / "validation_ordinaire"
    old, new = load_manifest(old_lot), load_manifest(new_lot)
    if {s["url"] for s in old["sources"].values()} & {s["url"] for s in new["sources"].values()}:
        raise ValueError("Une source de test a déjà été vue pendant le réglage.")
    phases = {}
    for phase, lot, records in (
        ("controle_regression", old_lot, [row for row in old["clips"] if row["split"] == "test"]),
        ("test_independant", new_lot, new["clips"]),
    ):
        rows = []
        for row in records:
            rows.append(analyze(lot, row))
            print(row["id"], flush=True)
        phases[phase] = {
            "toutes_alertes": summarize(rows, "avant"),
            "alertes_sans_contexte_ordinaire": summarize(rows, "apres"),
            "details": rows,
        }
    return {
        "seuil_visuel": media.VISION_THRESHOLD,
        "ecart_ordinaire": media.ORDINARY_ADVANTAGE_REQUIRED,
        "politique": "Alerte conservée avec mention de contexte si le filtre expérimental la retirerait.",
        "lots": phases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "resultats-contexte-ordinaire.json")
    args = parser.parse_args()
    result = evaluate()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

