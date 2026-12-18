"""Compare la détection, la transcription et les intervalles sur le lot chronométré."""

import argparse
import json
import re
import statistics
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOT = ROOT / "chronometrage"
TOLERANCE = 0.5
CHECKS = {
    "violence": ("violence_visuelle", "image_vidéo", "Violence visuelle"),
    "ecran": ("langage_grossier", "image_vidéo", "Texte à l’image"),
    "audio": ("langage_grossier", "audio", "Paroles"),
}


def tokens(text):
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.findall(r"[^\W_]+", plain)


def word_errors(reference, hypothesis):
    ref, hyp = tokens(reference), tokens(hypothesis)
    previous = list(range(len(hyp) + 1))
    for index, word in enumerate(ref, 1):
        current = [index]
        for column, candidate in enumerate(hyp, 1):
            current.append(min(previous[column] + 1, current[column - 1] + 1,
                               previous[column - 1] + (word != candidate)))
        previous = current
    return previous[-1], len(ref)


def matches(expected, predicted, *, compare_start):
    pairs = []
    for i, (start, end) in enumerate(expected):
        for j, (prediction, prediction_end) in enumerate(predicted):
            different = abs(start - prediction)
            if compare_start:
                accepted = start - TOLERANCE <= prediction <= end + TOLERANCE
            else:
                accepted = prediction <= end + TOLERANCE and prediction_end >= start - TOLERANCE
            if accepted:
                pairs.append((different, i, j))
    used_expected, used_predicted, errors = set(), set(), []
    for difference, i, j in sorted(pairs):
        if i not in used_expected and j not in used_predicted:
            used_expected.add(i)
            used_predicted.add(j)
            errors.append(round(difference, 3))
    return errors


def evaluate(legacy_root=None):
    if legacy_root:
        sys.path.insert(0, str(legacy_root))
    from app import media, text_model
    if legacy_root:
        from app.review import review
    else:
        from app.evaluation_worker import review_for_evaluation as review

    if legacy_root:
        # Reuse the transcription already computed by the legacy analysis.
        load_transcript = media.transcribe
        media.transcribe = lru_cache(maxsize=1)(load_transcript)
    records = json.loads((LOT / "annotations.json").read_text(encoding="utf-8"))
    rows = []
    for row in records:
        path = LOT / "medias" / (row["id"] + ".mp4")
        reference = row["transcription"]
        if legacy_root:
            result = review("", "", path, None)
            transcript = media.transcribe(path, result.duree_s)
            hypothesis = " ".join(text for _, _, text in transcript)
            reference_alert = bool(text_model.text_scores([reference])[0] >= text_model.TEXT_THRESHOLD)
        else:
            transcript = []
            result = review("", "", path, None, audio_trace=transcript)
            hypothesis = " ".join(segment.text for segment in transcript)
            ref_segment = media.SpeechSegment(0, float(result.duree_s), reference)
            reference_alert = any(text_model.audio_alert_candidates([ref_segment]))

        errors, words = word_errors(reference, hypothesis)
        controls = {check.nom: check.statut for check in result.controles}
        quality = {}
        for name, (category, element, control) in CHECKS.items():
            if controls[control] != "analysé":
                raise RuntimeError(f"{row['id']} : contrôle indisponible {control}")
            predicted = [(alert.debut_s, alert.fin_s if alert.fin_s is not None else alert.debut_s)
                         for alert in result.alertes if alert.categorie == category and alert.element == element
                         and alert.debut_s is not None]
            expected = row["intervalles_s"][name]
            quality[name] = {
                "attendu": expected, "predits": predicted,
                "erreurs_debut_s": matches(expected, predicted, compare_start=name != "audio")
            }
        rows.append({
            "id": row["id"], "transcription_reference": reference, "transcription_obtenue": hypothesis,
            "erreurs_mots": errors, "mots_reference": words, "alerte_audio_sur_reference": reference_alert,
            "minutages": quality,
        })
        print(row["id"], flush=True)

    scores = {}
    for name in CHECKS:
        samples = [row["minutages"][name] for row in rows]
        tp_clip = sum(bool(item["attendu"]) and bool(item["predits"]) for item in samples)
        positive = sum(bool(item["attendu"]) for item in samples)
        predicted = sum(bool(item["predits"]) for item in samples)
        expected_intervals = sum(len(item["attendu"]) for item in samples)
        predicted_intervals = sum(len(item["predits"]) for item in samples)
        errors = [error for item in samples for error in item["erreurs_debut_s"]]
        scores[name] = {
            "positifs_clips": positive, "alertes_clips": predicted, "vrais_positifs_clips": tp_clip,
            "precision_clip": tp_clip / predicted if predicted else 0,
            "rappel_clip": tp_clip / positive if positive else 0,
            "intervalles_attendus": expected_intervals, "intervalles_predits": predicted_intervals,
            "intervalles_retrouves": len(errors),
            "precision_temporelle": len(errors) / predicted_intervals if predicted_intervals else 0,
            "rappel_temporel": len(errors) / expected_intervals if expected_intervals else 0,
            "erreur_mediane_debut_s": round(statistics.median(errors), 3) if errors else None,
        }
    total_words = sum(row["mots_reference"] for row in rows)
    total_errors = sum(row["erreurs_mots"] for row in rows)
    return {
        "version": "initiale" if legacy_root else "amelioree",
        "tolerance_s": TOLERANCE, "clips": len(rows),
        "transcription": {"wer": total_errors / total_words, "erreurs": total_errors, "mots_reference": total_words},
        "scores": scores, "details": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-project", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "resultats-chronometrage.json")
    args = parser.parse_args()
    result = evaluate(args.baseline_project.resolve() if args.baseline_project else None)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

