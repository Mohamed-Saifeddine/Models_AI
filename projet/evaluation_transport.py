"""Mesure le contrôle des scènes de transport sur des extraits annotés."""
import argparse
import json
from pathlib import Path

from app import media
from app.review import visual_alerts
from evaluation_sport import metrics

ROOT = Path(__file__).resolve().parent


def compare(images, evidence, duration, row):
    result = {"id": row["id"], "classe": row["label"]}
    for key, enabled in (("avant", False), ("apres", True)):
        alerts = visual_alerts(images, evidence, duration, check_transport=enabled, check_illustrated_injury=False)
        result[key] = [[alert.debut_s, alert.fin_s] for alert in alerts]
    return result


def cases():
    for folder in ("validation_precision", "validation_ordinaire", "validation_sport", "chronometrage", "validation"):
        filename = "annotations.json" if folder == "chronometrage" else "manifest.json"
        doc = json.loads((ROOT / folder / filename).read_text(encoding="utf-8-sig"))
        if isinstance(doc, dict):
            rows = [row for row in doc["clips"] if row["split"] == "test"]
        else:
            rows = []
            for row in doc:
                expected = row["intervalles_s"]["violence"] if folder == "chronometrage" else row["violence"]
                rows.append({"id": row["id"], "label": "violence" if expected else "ordinaire"})
        yield folder, rows


def evaluate():
    lots = {}
    for folder, rows in cases():
        details = []
        for row in rows:
            path = ROOT / folder / "medias" / (row["id"] + ".mp4")
            frames, duration, _ = media.video_frames(path)
            images = [("image_vidéo", second, image) for second, image in frames]
            evidence = media.vision_evidence([image for _, image in frames])
            details.append(compare(images, evidence, duration, row))
            print(row["id"], flush=True)
        lots[folder] = {key: metrics(details, key) for key in ("avant", "apres")}
        lots[folder]["details"] = details
    return {"marge_transport": media.TRANSPORT_ADVANTAGE, "lots": lots}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "resultats-transport.json")
    args = parser.parse_args()
    args.output.write_text(json.dumps(evaluate(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
