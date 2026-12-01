import logging

from . import media
from .schemas import Alert, Check, Review
from .text_model import TEXT_THRESHOLD, audio_alert_candidates, text_scores

LOGGER = logging.getLogger(__name__)
VISUAL_EVIDENCE = "Image rapprochée des exemples de violence par le modèle. Vérifier le contexte."


def visual_alerts(images, evidence, duration, *, require_confirmation=True):
    start = last = None
    peak = 0.0
    ordinary_context = False
    confirmed = False
    confirmations = media.confirm_visual_frames(images, evidence)
    for (element, timestamp, _), entry, corroborated in zip(images, evidence, confirmations, strict=True):
        score = entry.sport
        match = score >= media.VISION_THRESHOLD
        ordinary_frame = entry.ordinary < media.VISION_THRESHOLD
        if element == "miniature":
            if match:
                yield Alert(categorie="violence_visuelle", element=element,
                            score=round(score, 3), preuve=VISUAL_EVIDENCE,
                            contexte="ordinaire_possible" if ordinary_frame else None)
            continue
        if match:
            if start is None:
                start, peak = timestamp, score
                ordinary_context = ordinary_frame
                confirmed = corroborated
            else:
                ordinary_context = ordinary_context and ordinary_frame
                confirmed = confirmed or corroborated
            last = timestamp
            peak = max(peak, score)
        elif start is not None:
            if confirmed or not require_confirmation:
                yield visual_interval(start, timestamp, peak, ordinary_context)
            start = None
    if start is not None and (confirmed or not require_confirmation):
        yield visual_interval(start, min(duration, last + media.FRAME_INTERVAL), peak, ordinary_context)


def visual_interval(start, end, score, ordinary_context):
    return Alert(categorie="violence_visuelle", element="image_vidéo", debut_s=start, fin_s=round(end, 2),
                 score=round(score, 3), preuve=VISUAL_EVIDENCE,
                 contexte="ordinaire_possible" if ordinary_context else None)


def review(title, description, video_path, thumbnail_path, *, audio_trace=None):
    inputs = [
        (element, text, None, None)
        for element, text in (("titre", title), ("description", description))
        if text.strip()
    ]
    checks = [Check(nom="Métadonnées", statut="analysé" if inputs else "non_fourni")]
    images = []
    duration = None
    has_audio = False
    if thumbnail_path:
        images.append(("miniature", None, media.load_image(thumbnail_path)))
    if video_path:
        frames, duration, has_audio = media.video_frames(video_path)
        images.extend(("image_vidéo", timestamp, image) for timestamp, image in frames)

    alerts = []
    if images:
        try:
            ocr_inputs = []
            previous_video_text = None
            for element, timestamp, image in images:
                text = media.visible_text(image).strip()
                if text and (element == "miniature" or text != previous_video_text):
                    ocr_inputs.append((element, text, timestamp, None))
                if element == "image_vidéo":
                    previous_video_text = text
            inputs.extend(ocr_inputs)
            checks.append(Check(nom="Texte à l’image", statut="analysé", note=f"{len(images)} images examinées."))
        except Exception:
            LOGGER.warning("OCR indisponible")
            checks.append(Check(nom="Texte à l’image", statut="indisponible"))
        try:
            scores = media.vision_evidence([image for _, _, image in images])
            alerts.extend(visual_alerts(images, scores, duration))
            checks.append(Check(nom="Violence visuelle", statut="analysé", note=f"{len(images)} images examinées."))
        except Exception:
            LOGGER.warning("Modèle visuel indisponible")
            checks.append(Check(nom="Violence visuelle", statut="indisponible"))
    else:
        checks.extend(Check(nom=name, statut="non_fourni") for name in ("Texte à l’image", "Violence visuelle"))

    if has_audio:
        try:
            segments = media.transcribe(video_path, duration)
            if audio_trace is not None:
                audio_trace.extend(segments)
            for start, end, text, score in audio_alert_candidates(segments):
                alerts.append(Alert(
                    categorie="langage_grossier", element="audio", debut_s=start, fin_s=end,
                    score=round(score, 3), preuve=text[:500],
                ))
            checks.append(Check(nom="Paroles", statut="analysé", note=f"{len(segments)} segments transcrits."))
        except Exception:
            LOGGER.warning("Transcription indisponible")
            checks.append(Check(nom="Paroles", statut="indisponible"))
    else:
        note = "Le MP4 ne contient pas de piste audio." if video_path else None
        checks.append(Check(nom="Paroles", statut="non_fourni", note=note))

    for (element, text, start, end), score in zip(inputs, text_scores([row[1] for row in inputs]), strict=True):
        if score >= TEXT_THRESHOLD:
            alerts.append(Alert(
                categorie="langage_grossier", element=element, debut_s=start, fin_s=end,
                score=round(float(score), 3), preuve=text[:500],
            ))
    alerts.sort(key=lambda alert: (alert.debut_s is not None, alert.debut_s or 0, alert.categorie))
    return Review(alertes=alerts, controles=checks, duree_s=round(duration, 2) if duration else None)
