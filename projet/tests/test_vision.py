from app.media import VISION_THRESHOLD, VisualEvidence, ordinary_context_score, visual_score_pair
from app.review import visual_alerts


def test_context_can_reduce_sports_false_alarm():
    before, after = visual_score_pair([10, 9, 4, 5], [8], [9.5])
    assert before >= VISION_THRESHOLD > after


def test_explicit_signal_keeps_same_score_in_sports_context():
    before, after = visual_score_pair([7, 8, 10, 6], [8], [11])
    assert before == after
    assert after >= VISION_THRESHOLD


def test_ordinary_context_remains_below_threshold():
    before, after = visual_score_pair([5, 6, 4, 3], [8], [4])
    assert after <= before < VISION_THRESHOLD



def test_ordinary_context_can_reject_a_shot_like_frame():
    assert ordinary_context_score(0.95, [4, 6, 7, 10], [14]) < VISION_THRESHOLD


def test_ordinary_context_preserves_assault_in_same_room():
    assert ordinary_context_score(0.95, [10, 6, 7, 9], [11]) == 0.95


def test_shot_stronger_than_ordinary_prompt_remains_flagged():
    assert ordinary_context_score(0.95, [4, 6, 7, 10], [8]) >= VISION_THRESHOLD


def test_weak_ordinary_advantage_does_not_remove_alert():
    assert ordinary_context_score(0.95, [4, 6, 7, 10], [11]) >= VISION_THRESHOLD

def test_moderate_firearm_evidence_requires_neighboring_video_frames():
    shot = VisualEvidence(0.95, 0.95, 0.90, False, 5.0)
    images = [("image_vidéo", 0.0, None), ("image_vidéo", 1.0, None), ("image_vidéo", 3.0, None)]
    alert, = visual_alerts(images, [shot, shot, shot], 4.0)
    assert (alert.debut_s, alert.fin_s) == (0.0, 4.0)
    assert list(visual_alerts([images[0], images[2]], [shot, shot], 4.0)) == []


def test_strong_isolated_firearm_and_thumbnail_keep_their_alerts():
    shot = VisualEvidence(0.95, 0.95, 0.90, False, 7.0)
    weak = VisualEvidence(0.95, 0.95, 0.90, False, 0.0)
    images = [("miniature", None, None), ("image_vidéo", 3.0, None)]
    alerts = list(visual_alerts(images, [weak, shot], 4.0))
    assert [(alert.element, alert.debut_s) for alert in alerts] == [("miniature", None), ("image_vidéo", 3.0)]


def test_transport_context_cannot_corroborate_a_neighboring_video_frame():
    train = VisualEvidence(0.95, 0.95, 0.90, False, 7.0, transport_dominant=True)
    moderate = VisualEvidence(0.95, 0.95, 0.90, False, 5.0)
    images = [("image_vidéo", 0.0, None), ("image_vidéo", 1.0, None)]
    assert list(visual_alerts(images, [train, moderate], 2.0)) == []
    assert len(list(visual_alerts(images, [train, moderate], 2.0, check_transport=False))) == 1


def test_illustrated_injury_can_confirm_a_video_frame():
    images = [("image_vidéo", 0.0, None)]
    score = VisualEvidence(0.55, 0.55, 0.55, False, 0.0, illustrated_injury=0.85)
    alert, = visual_alerts(images, [score], 1.0)
    assert alert.score == 0.85
    assert list(visual_alerts(images, [score], 1.0, check_illustrated_injury=False)) == []

def test_yolo_groups_consecutive_detections_and_keeps_best_frame(monkeypatch):
    from app import objects

    first, best, empty = object(), object(), object()
    detections = {
        first: [objects.Detection("couteau", 0.4, (0.1, 0.2, 0.4, 0.6))],
        best: [objects.Detection("couteau", 0.8, (0.2, 0.3, 0.5, 0.7))],
        empty: [],
    }
    monkeypatch.setattr(objects, "detect", lambda image: detections[image])
    passages = objects.passages([
        ("image_vidéo", 0.0, first),
        ("image_vidéo", 1.0, best),
        ("image_vidéo", 2.0, empty),
        ("image_vidéo", 3.0, first),
    ], 4.0)
    assert [(start, end, sample) for _, start, end, sample, _, _ in passages] == [
        (0.0, 2.0, 1.0), (3.0, 4.0, 3.0),
    ]
    assert passages[0][-1][0].confidence == 0.8


def test_illustration_model_preserves_distant_images_and_strong_firearms():
    from dataclasses import replace
    import numpy as np
    from app.detection_v2 import load_model, refine_illustrations

    model = load_model("blessures")
    vectors = model.illustration_vectors_
    neutral = vectors[model.predict_proba(vectors)[:, 1].argmin()]
    original = VisualEvidence(0.99, 0.99, 0.99, True, 0.0, illustrated_injury=0.95)
    gun = replace(original, firearm_margin=7.0)
    filtered, distant, preserved = refine_illustrations(
        [original, original, gun], [neutral, -neutral, neutral], model
    )
    assert filtered.sport == filtered.illustrated_injury == 0
    assert distant == original
    assert preserved == gun
