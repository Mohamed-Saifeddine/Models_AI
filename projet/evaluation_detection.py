"""Compare les décisions écrites et visuelles de deux versions du détecteur."""
import json
from pathlib import Path

from app import media
from app.review import visual_alerts
from app.text_model import TEXT_THRESHOLD, WRITTEN_THRESHOLD, text_scores, written_scores
from evaluation import metrics

ROOT = Path(__file__).resolve().parent
LOT = ROOT / "validation_detection"
CLIP_FOLDERS = (
    "demo", "validation_publication/medias", "validation/medias", "chronometrage/medias",
    "validation_ordinaire/medias", "validation_precision/medias", "validation_sport/medias",
)


def intervals(images, duration):
    evidence = media.vision_evidence([image for _, _, image in images])
    return {
        name: [[alert.debut_s, alert.fin_s] for alert in visual_alerts(
            images, evidence, duration, check_illustrated_injury=enabled,
        )]
        for name, enabled in (("avant", False), ("apres", True))
    }


def scored(rows):
    return {name: metrics([row["attendu"] for row in rows], [row[name] for row in rows])
            for name in ("avant", "apres")}


def main():
    manifest = json.loads((LOT / "manifest.json").read_text(encoding="utf-8"))
    text_rows = manifest["texte"]
    texts = [row["texte"] for row in text_rows]
    for row, before, after in zip(text_rows, text_scores(texts), written_scores(texts), strict=True):
        row["avant"] = bool(before >= TEXT_THRESHOLD)
        row["apres"] = bool(after >= WRITTEN_THRESHOLD)
    image_rows = manifest["images"]
    image_entries = [("miniature", None, media.load_image(LOT / "images" / (row["id"] + ".png")))
                     for row in image_rows]
    evidence = media.vision_evidence([image for _, _, image in image_entries])
    for row, entry, score in zip(image_rows, image_entries, evidence, strict=True):
        for name, enabled in (("avant", False), ("apres", True)):
            row[name] = bool(list(visual_alerts([entry], [score], None, check_illustrated_injury=enabled)))

    changed = []
    count = 0
    for folder in CLIP_FOLDERS:
        for path in sorted((ROOT / folder).glob("*.mp4")):
            frames, duration, _ = media.video_frames(path)
            result = intervals([("image_vidéo", second, frame) for second, frame in frames], duration)
            count += 1
            if result["avant"] != result["apres"]:
                changed.append({"lot": folder, "id": path.stem, **result})
        print(folder, flush=True)
    result = {
        "texte": {**scored(text_rows), "details": text_rows},
        "images": {**scored(image_rows), "details": image_rows},
        "clips_controles": count,
        "intervalles_modifies": changed,
    }
    (ROOT / "resultats-detection.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()
