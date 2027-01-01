import math
from base64 import b64decode
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import media, objects
from app.main import MAX_REQUEST, app, access

KEY = "test-key-1234567890"
AUTH = {"Authorization": f"Bearer {KEY}"}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("MONITORING_DB", str(tmp_path / "monitoring.sqlite3"))
    monkeypatch.setattr(objects, "detect", lambda image: [])
    monkeypatch.setenv("APP_API_KEY", KEY)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    with access.lock:
        access.clients.clear()
        access.counts.clear()
    with TestClient(app, base_url='http://127.0.0.1') as client:
        yield client


def analyze(client, title="", **files):
    parts = {"titre": (None, title), **files}
    return client.post("/api/analyser", files=parts, headers=AUTH)


def test_auth_and_schema(client):
    assert client.get("/health").status_code == 200
    assert client.get("/api/monitoring").status_code == 401
    assert client.get("/api/monitoring", headers=AUTH).status_code == 200
    schema = client.get("/openapi.json").json()
    operation = schema["paths"]["/api/analyser"]["post"]
    assert "multipart/form-data" in operation["requestBody"]["content"]
    assert operation["security"] == [{"HTTPBearer": []}]


def test_missing_key_fails_closed(client, monkeypatch):
    monkeypatch.delenv("APP_API_KEY")
    assert client.get("/api/monitoring", headers=AUTH).status_code == 503


def test_text_report(client):
    response = analyze(client, "Merde, tout le tournage est perdu !")
    assert response.status_code == 200
    alert = response.json()["alertes"][0]
    assert (alert["categorie"], alert["element"], alert["debut_s"]) == ("langage_grossier", "titre", None)
    assert alert["statut"] == "à vérifier"
    assert alert["source"]["id"] == "langage-titre"
    assert alert["image_jpeg_base64"] is None
    assert response.headers["Cache-Control"] == "no-store"
    assert not analyze(client, "Bienvenue à la réunion.").json()["alertes"]


def test_rejects_bad_upload(client):
    assert analyze(client).status_code == 422
    assert analyze(client, miniature=("faux.png", b"not an image", "image/png")).status_code == 422
    response = client.post("/api/analyser", headers={**AUTH, "Content-Length": str(MAX_REQUEST + 1)})
    assert response.status_code == 413
    response = client.post("/api/analyser", files=[("titre", (None, "a")), ("titre", (None, "b"))], headers=AUTH)
    assert response.status_code in (400, 422)


def test_image_and_audio_report(client, monkeypatch):
    image = Image.new("RGB", (40, 40))
    png = BytesIO()
    image.save(png, format="PNG")
    monkeypatch.setattr(media, "video_frames", lambda path: ([(second, image) for second in (2.0, 3.0, 4.0, 5.0)], 6.0, True))
    monkeypatch.setattr(media, "vision_evidence", lambda images, **kwargs: [media.VisualEvidence(0.8, 0.8, 0.8, True, -math.inf)] * len(images))
    monkeypatch.setattr(media, "visible_text", lambda image: "MERDE !")
    monkeypatch.setattr(media, "transcribe", lambda path, duration: [media.SpeechSegment(
                            0.6, 2.0, "Oh, merde !", (media.SpeechWord(1.0, 1.7, "merde"),)
                        )])
    response = analyze(
        client, video=("clip.mp4", b"mock", "video/mp4"),
        miniature=("image.png", png.getvalue(), "image/png"),
    )
    assert response.status_code == 200
    alerts = response.json()["alertes"]
    assert len(alerts) == 5
    visual, = [alert for alert in alerts if alert["categorie"] == "violence_visuelle" and alert["element"] == "image_vidéo"]
    assert visual["source"]["id"] == "violence-contexte"
    assert visual["image_seconde"] == 2.0
    with Image.open(BytesIO(b64decode(visual["image_jpeg_base64"]))) as preview:
        assert preview.format == "JPEG"
    assert any((alert["element"], alert["debut_s"], alert["fin_s"]) == ("audio", 1.0, 1.7) for alert in alerts)
    assert any((alert["categorie"], alert["debut_s"], alert["fin_s"]) == ("violence_visuelle", 2.0, 6.0)
               for alert in alerts)
    assert sum(alert["element"] == "image_vidéo" and alert["categorie"] == "violence_visuelle" for alert in alerts) == 1


def test_unavailable_model_is_visible(client, monkeypatch):
    def missing(images, **kwargs):
        raise OSError("unavailable")

    png = BytesIO()
    Image.new("RGB", (40, 40)).save(png, format="PNG")
    monkeypatch.setattr(media, "vision_evidence", missing)
    monkeypatch.setattr(media, "visible_text", lambda image: "")
    report = analyze(client, miniature=("image.png", png.getvalue(), "image/png")).json()
    assert any(check["nom"] == "Violence visuelle" and check["statut"] == "indisponible" for check in report["controles"])
    assert client.get("/api/monitoring", headers=AUTH).json()["compteurs"]["analyses_partielles"] >= 1


def test_assistant_cites_and_abstains(client):
    response = client.post("/api/assistant", headers=AUTH, json={
        "question": "Pourquoi cette alerte ?", "categorie": "violence_visuelle", "element": "miniature",
    })
    assert response.status_code == 200
    sources = response.json()["sources"]
    assert sources[0]["url"] == "https://support.google.com/youtube/answer/9229980?hl=fr"
    outside = client.post("/api/assistant", headers=AUTH, json={"question": "Quel est le diamètre de Mars ?"}).json()
    assert outside["mode"] == "hors_corpus"
    assert outside["sources"] == []


def test_feedback_updates_aggregate(client):
    before = client.get("/api/monitoring", headers=AUTH).json()["compteurs"]
    response = client.post("/api/avis", headers=AUTH, json={"categorie": "langage_grossier", "choix": "confirmée"})
    assert response.status_code == 204
    after = client.get("/api/monitoring", headers=AUTH).json()["compteurs"]
    assert after["avis_langage_grossier_confirmée"] == before.get("avis_langage_grossier_confirmée", 0) + 1


def test_uncertain_ordinary_context_keeps_alert_and_adds_hint(client, monkeypatch):
    png = BytesIO()
    Image.new("RGB", (40, 40)).save(png, format="PNG")
    monkeypatch.setattr(media, "vision_evidence", lambda images, **kwargs: [media.VisualEvidence(0.96, 0.94, 0.30, False, -math.inf)])
    monkeypatch.setattr(media, "visible_text", lambda image: "")
    report = analyze(client, miniature=("image.png", png.getvalue(), "image/png")).json()
    alert, = report["alertes"]
    assert (alert["categorie"], alert["contexte"]) == ("violence_visuelle", "ordinaire_possible")
    assert alert["score"] == 0.94


def test_written_alerts_distinguish_masked_profanity_from_inventory(client):
    assert not analyze(client, "Inventaire des outils").json()["alertes"]
    for title in ("M#rde, on a envoyé la mauvaise version.", "Quel b•rdel !", "P_tain !"):
        alerts = analyze(client, title).json()["alertes"]
        assert any(alert["element"] == "titre" for alert in alerts)

def test_yolo_alert_has_localization_and_can_be_reviewed(client, monkeypatch):
    monkeypatch.setattr(objects, "detect", lambda image: [
        objects.Detection("couteau", 0.8, (0.1, 0.2, 0.7, 0.8)),
    ])
    monkeypatch.setattr(media, "visible_text", lambda image: "")
    monkeypatch.setattr(media, "vision_evidence", lambda images, **kwargs: [
        media.VisualEvidence(0.1, 0.1, 0.1, False, 0.0) for _ in images
    ])
    png = BytesIO()
    Image.new("RGB", (40, 40), "white").save(png, format="PNG")
    report = analyze(client, miniature=("image.png", png.getvalue(), "image/png")).json()
    alert, = report["alertes"]
    assert alert["categorie"] == "objet_sensible"
    assert alert["objets"][0]["cadre"] == [0.1, 0.2, 0.7, 0.8]
    assert alert["image_jpeg_base64"]
    assert client.post("/api/avis", headers=AUTH,
                       json={"categorie": "objet_sensible", "choix": "écartée"}).status_code == 204

def test_evaluation_worker_combines_audio_and_visual_reports(monkeypatch):
    from app import evaluation_worker

    monkeypatch.setenv("APP_EVALUATION_ISOLATED", "1")
    calls = []

    def simulate(request):
        calls.append(request)
        audio = request.get("analyse_visual") is False
        category = "audio" if audio else "image_vidéo"
        check = "Paroles" if audio else "Violence visuelle"
        return {
            "report": {"alertes": [{"categorie": "langage_grossier" if audio else "violence_visuelle",
                                    "element": category, "debut_s": 2 if audio else 1,
                                    "score": 0.9, "preuve": "test"}],
                       "controles": [{"nom": "Métadonnées", "statut": "non_fourni"},
                                     {"nom": check, "statut": "analysé"}], "duree_s": 4},
            "trace": [{"start": 2, "end": 3, "text": "test", "words": []}] if audio else [],
        }

    monkeypatch.setattr(evaluation_worker, "run_worker", simulate)
    trace = []
    result = evaluation_worker.review_for_evaluation("titre", "", "clip.mp4", None, audio_trace=trace)
    assert [alert.element for alert in result.alertes] == ["image_vidéo", "audio"]
    assert [check.nom for check in result.controles] == ["Métadonnées", "Paroles", "Violence visuelle"]
    assert len(trace) == 1
    assert calls[0]["title"] == "" and calls[1]["title"] == "titre"


def test_correction_requires_auth_and_keeps_original_input(client):
    body = {"categorie": "langage_grossier", "element": "titre", "texte": "Merde, le tournage est perdu !"}
    assert client.post("/api/correction", json=body).status_code == 401
    proposal = client.post("/api/correction", headers=AUTH, json=body).json()
    assert proposal["proposition"] == "Le tournage est perdu !"
    assert not analyze(client, proposal["proposition"]).json()["alertes"]
    assert analyze(client, body["texte"]).json()["alertes"]


def test_correction_passage_and_invalid_interval(client):
    body = {"categorie": "langage_grossier", "element": "audio", "debut_s": 1.2, "fin_s": 1.8}
    proposal = client.post("/api/correction", headers=AUTH, json=body).json()
    assert "1.20" in proposal["conseil"] and "1.80" in proposal["conseil"]
    assert proposal["proposition"] is None
    assert client.post("/api/correction", headers=AUTH, json={**body, "fin_s": 1}).status_code == 422


def test_correction_rechecks_local_llm_output(client, monkeypatch):
    from app import correction

    payload = {"categorie": "langage_grossier", "element": "description",
               "texte": "Sir t9awed a sahbi"}
    monkeypatch.setattr(correction, "DARIJA_REPLACEMENTS", {})
    monkeypatch.setattr(correction, "local_rewrite", lambda *args: "Merde, c'est incroyable !")
    result = client.post("/api/correction", headers=AUTH, json=payload).json()
    assert result["proposition"] is None
    monkeypatch.setattr(correction, "local_rewrite", lambda *args: "Je préfère arrêter la discussion.")
    result = client.post("/api/correction", headers=AUTH, json=payload).json()
    assert result["mode"] == "ollama"
    assert result["proposition"] == "Je préfère arrêter la discussion."


def test_new_text_model_detects_darija(client):
    assert analyze(client, "Hadchi khra, ma khdemch").json()["alertes"]
    assert not analyze(client, "Hadchi zwin, ma khdemch").json()["alertes"]


def test_darija_correction_with_no_llm(client):
    payload = {"categorie": "langage_grossier", "element": "titre", "texte": "Sir t9awed a sahbi"}
    result = client.post("/api/correction", headers=AUTH, json=payload).json()
    assert result["mode"] == "regles"
    assert result["proposition"] == "Khallini f tiqar a sahbi"


def test_auth_before_validation_and_recovery(client, monkeypatch):
    from app import security
    now = [10.0]
    monkeypatch.setattr(security, "monotonic", lambda: now[0])
    for _ in range(security.MAX_FAILURES):
        assert client.post("/api/assistant", content=b"invalid").status_code == 401
    limited = client.get("/api/monitoring")
    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "60"
    valid = client.get("/api/monitoring", headers=AUTH)
    assert valid.status_code == 200
    assert valid.json()["securite"] == {"acces_refuses": 5, "limites": 1}
    now[0] += 60
    assert client.get("/api/monitoring").status_code == 401


def test_request_rate_is_bounded(client, monkeypatch):
    from app import security
    monkeypatch.setattr(security, "MAX_CALLS", 2)
    for _ in range(2):
        assert client.get("/api/monitoring", headers=AUTH).status_code == 200
    response = analyze(client, "Bonjour")
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0
    assert client.get("/health").status_code == 200


def test_local_host_and_origin(client):
    assert client.get("/health", headers={"Host": "other.invalid"}).status_code == 400
    assert client.get("/api/monitoring", headers={**AUTH, "Origin": "https://other.invalid"}).status_code == 403
    response = client.get("/api/monitoring", headers={**AUTH, "Origin": "http://127.0.0.1"})
    assert response.status_code == 200
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert "microphone=()" in response.headers["permissions-policy"]
    assert "frame-ancestors 'none'" in client.get("/").headers["content-security-policy"]


def test_actual_body_length_and_private_error(client):
    headers = {**AUTH, "Content-Type": "application/json"}
    for size, status in (("1", 413), ("100", 400), ("9000", 413)):
        result = client.post("/api/assistant", headers={**headers, "Content-Length": size}, content=b"{}")
        assert result.status_code == status
    assert client.post("/api/assistant", headers=AUTH, content=b"{}").status_code == 415
    private = "confidentiel" * 70
    response = client.post("/api/assistant", headers=AUTH, json={"question": private})
    assert response.status_code == 422
    assert "confidentiel" not in response.text
    assert client.get("/api/monitoring", headers=AUTH).json()["securite"]["corps_refuses"] == 4


def test_ollama_local_only_and_bounded(monkeypatch):
    from app import ollama
    monkeypatch.setenv("OLLAMA_URL", "https://example.invalid")
    assert ollama.generate({}, timeout=1) is None
    monkeypatch.setenv("OLLAMA_URL", "http://host.docker.internal:11434")
    assert ollama.endpoint() == "http://host.docker.internal:11434/api/generate"
    assert ollama.slot.acquire(blocking=False)
    try:
        assert ollama.generate({}, timeout=1) is None
    finally:
        ollama.slot.release()
    assert ollama.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.invalid") is None
    assert ollama.MAX_RESPONSE == 65536


def test_upload_timeout_releases_slot(client, monkeypatch):
    from app import security
    monkeypatch.setattr(security, "BODY_TIMEOUT", 0)
    response = analyze(client, "Un titre")
    assert response.status_code == 408
    monkeypatch.setattr(security, "BODY_TIMEOUT", 60)
    assert analyze(client, "Un titre").status_code == 200


def test_ollama_rejects_large_response_and_releases_slot(monkeypatch):
    from app import ollama

    class FakeServer:
        def open(self, request, timeout):
            return BytesIO(b"x" * (ollama.MAX_RESPONSE + 1))

    monkeypatch.setattr(ollama, "build_opener", lambda *args: FakeServer())
    monkeypatch.delenv("OLLAMA_URL", raising=False)
    assert ollama.generate({}, timeout=1) is None
    assert ollama.slot.acquire(blocking=False)
    ollama.slot.release()


def test_audio_language_choice_and_validation(client, monkeypatch):
    image = Image.new("RGB", (40, 40))
    monkeypatch.setattr(media, "video_frames", lambda path: ([(0, image)], 5.0, True))
    monkeypatch.setattr(media, "visible_text", lambda image: "")
    monkeypatch.setattr(media, "vision_evidence", lambda images, **kwargs: [
        media.VisualEvidence(0.1, 0.1, 0.1, False, 0.0) for _ in images
    ])
    languages = []
    def fake_transcribe(path, duration, language="fr"):
        languages.append(language)
        return [media.SpeechSegment(1, 3, "هادشي خرا", (media.SpeechWord(2, 2.5, "خُرَا"),))]
    monkeypatch.setattr(media, "transcribe", fake_transcribe)
    for language in ("ar", "auto"):
        response = client.post("/api/analyser", headers=AUTH, files={
            "langue": (None, language), "video": ("clip.mp4", b"mock", "video/mp4")
        })
        alert, = response.json()["alertes"]
        assert (alert["element"], alert["debut_s"], alert["fin_s"]) == ("audio", 2, 2.5)
    assert languages == ["ar", None]
    assert analyze(client, "Titre", langue=(None, "bad")).status_code == 422


def test_audio_ambiguous_and_neutral_expressions():
    from app.audio import candidates
    for expression in ("Quelle salle au prix", "Quel bordèle", "هدش خورا", "سيروتا قول", "وما كليلخ"):
        alert, = candidates([media.SpeechSegment(1, 3, expression)])
        assert alert[2].startswith("À réécouter")
    assert list(candidates([media.SpeechSegment(1, 3, "ومكلخ")]))
    for expression in ("La salle ouvre à midi", "Le prix des billets", "والحمر", "هادشي زوين"):
        assert list(candidates([media.SpeechSegment(1, 3, expression)])) == []
