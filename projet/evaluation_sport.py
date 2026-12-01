"""Mesure les faux signalements sportifs et le rappel, par source et par lot."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from app import media

ROOT = Path(__file__).resolve().parent
LOT = ROOT / "validation_sport"


def evaluate_clip(path, row):
    frames, _, _ = media.video_frames(path)
    stats = media.vision_score_pairs([image for _, image in frames])
    timestamps = defaultdict(list)
    for (second, _), (before, after) in zip(frames, stats, strict=True):
        if before >= media.VISION_THRESHOLD:
            timestamps["avant"].append(second)
        if after >= media.VISION_THRESHOLD:
            timestamps["apres"].append(second)
    return {
        "id": row["id"], "source": row.get("source"), "classe": row["label"],
        "avant": timestamps["avant"], "apres": timestamps["apres"],
        "images_analysees": len(frames),
    }


def metrics(rows, column):
    true_positive = sum(row["classe"] == "violence" and bool(row[column]) for row in rows)
    expected_positive = sum(row["classe"] == "violence" for row in rows)
    alerted = sum(bool(row[column]) for row in rows)
    sports = [row for row in rows if row["classe"] == "sport"]
    return {
        "clips": len(rows),
        "positifs_attendus": expected_positive,
        "vrais_positifs": true_positive,
        "faux_positifs": alerted - true_positive,
        "faux_negatifs": expected_positive - true_positive,
        "precision": true_positive / alerted if alerted else None,
        "rappel": true_positive / expected_positive if expected_positive else None,
        "clips_sportifs": len(sports),
        "fausses_alertes_sportives": sum(bool(row[column]) for row in sports),
    }


def evaluate():
    manifest = json.loads((LOT / "manifest.json").read_text(encoding="utf-8"))
    known = defaultdict(set)
    for row in manifest["clips"]:
        known[row["source"]].add(row["split"])
    if any(len(splits) > 1 for splits in known.values()):
        raise ValueError("Une source apparaît dans les deux lots.")

    rows = defaultdict(list)
    for row in manifest["clips"]:
        path = LOT / "medias" / (row["id"] + ".mp4")
        rows[row["split"]].append(evaluate_clip(path, row))
        print(row["id"], flush=True)

    synthetic = {
        "t01": "violence", "t03": "violence", "t05": "violence", "t09": "violence",
        "t02": "sport", "t07": "sport",
    }
    for clip, label in synthetic.items():
        path = ROOT / "chronometrage" / "medias" / (clip + ".mp4")
        rows["regression_calibration"].append(evaluate_clip(path, {"id": clip, "label": label}))
        print(clip, flush=True)
    return {
        "seuil_visuel": media.VISION_THRESHOLD, "ecart_sport": media.SPORT_MIN_GAP,
        "ecart_signal_explicite": media.EXPLICIT_VISUAL_GAP,
        "lots": {
            split: {"avant": metrics(samples, "avant"), "apres": metrics(samples, "apres"), "details": samples}
            for split, samples in rows.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "resultats-sport.json")
    args = parser.parse_args()
    args.output.write_text(json.dumps(evaluate(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

