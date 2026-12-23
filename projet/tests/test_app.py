import math
from base64 import b64decode
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import media, objects
from app.main import MAX_REQUEST, app

KEY = "test-key-1234567890"
AUTH = {"Authorization": f"Bearer {KEY}"}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("MONITORING_DB", str(tmp_path / "monitoring.sqlite3"))
    monkeypatch.setattr(objects, "detect", lambda image: [])
    monkeypatch.setenv("APP_API_KEY", KEY)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    with TestClient(app) as client:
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
    monkeypatch.setattr(media, "vision_evidence", lambda images: [media.VisualEvidence(0.8, 0.8, 0.8, True, -math.inf)] * len(images))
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
    def missing(images):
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
    monkeypatch.setattr(media, "vision_evidence", lambda images: [media.VisualEvidence(0.96, 0.94, 0.30, False, -math.inf)])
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
    monkeypatch.setattr(media, "vision_evidence", lambda images: [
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
