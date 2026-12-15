import hmac
import os
import shutil
import tempfile
import threading
import time
from collections import Counter, deque
from pathlib import Path
from statistics import median
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.datastructures import UploadFile
from starlette.staticfiles import StaticFiles

from .assistant import answer
from .media import InvalidMedia
from .review import review
from .schemas import Answer, Feedback, PublicationReview, Question
from .text_model import ROOT

MAX_UPLOAD = 30 * 1024 * 1024
MAX_THUMBNAIL = 5 * 1024 * 1024
MAX_REQUEST = MAX_UPLOAD + MAX_THUMBNAIL + 64 * 1024
MAX_JSON_REQUEST = 8192
WEB = ROOT / "web"
app = FastAPI(title="Vérification YouTube", version="0.1.0", description=(
    "Aide à la relecture de vidéos en français. Les analyses produisent des alertes à vérifier."
))
app.mount("/assets", StaticFiles(directory=WEB), name="assets")
bearer = HTTPBearer(auto_error=False)
review_slot = threading.BoundedSemaphore(1)
metric_lock = threading.Lock()
counts = Counter()
latencies = deque(maxlen=100)


def require_key(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    expected = os.getenv("APP_API_KEY", "")
    if len(expected) < 16:
        raise HTTPException(503, "Le serveur doit définir APP_API_KEY (16 caractères minimum).")
    if not credentials or not hmac.compare_digest(credentials.credentials.encode(), expected.encode()):
        raise HTTPException(401, "Clé d’accès invalide.", headers={"WWW-Authenticate": "Bearer"})


auth = [Depends(require_key)]


@app.middleware("http")
async def response_headers(request, call_next):
    if request.method == "POST" and request.url.path in {"/api/assistant", "/api/avis"}:
        size = content_length(request)
        if size is None:
            response = JSONResponse({"detail": "La longueur de la requête est requise."}, status_code=411)
        elif size > MAX_JSON_REQUEST:
            response = JSONResponse({"detail": "La taille de la requête dépasse la limite."}, status_code=413)
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    if request.url.path == "/":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            "form-action 'self'; media-src 'self' blob:; img-src 'self' data:"
        )
    return response


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(WEB / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


def content_length(request):
    size = request.headers.get("content-length", "")
    if len(size) <= 10 and size.isascii() and size.isdecimal():
        return int(size)
    return None


def checked_text(form, name, limit):
    value = form.get(name, "")
    if not isinstance(value, str) or len(value) > limit:
        raise HTTPException(422, f"Le champ {name} dépasse {limit} caractères ou est invalide.")
    return value.strip()


def copy_upload(upload, path, limit):
    if upload is None:
        return None
    if not isinstance(upload, UploadFile) or not upload.size:
        raise HTTPException(422, "Le fichier reçu est vide ou invalide.")
    if upload.size > limit:
        raise HTTPException(413, f"La taille maximale de ce fichier est {limit // (1024 * 1024)} Mio.")
    with path.open("wb") as target:
        shutil.copyfileobj(upload.file, target)
    return path


UPLOAD_SCHEMA = {
    "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "properties": {
            "titre": {"type": "string", "maxLength": 200},
            "description": {"type": "string", "maxLength": 3000},
            "video": {"type": "string", "format": "binary", "description": "MP4, 30 Mio, 60 secondes"},
            "miniature": {"type": "string", "format": "binary", "description": "PNG, JPEG, WebP, 5 Mio"},
        },
    }}}},
}


@app.post("/api/analyser", response_model=PublicationReview, dependencies=auth, openapi_extra=UPLOAD_SCHEMA)
async def analyze(request: Request):
    size = content_length(request)
    if size is None:
        raise HTTPException(411, "La longueur du chargement est requise.")
    if size > MAX_REQUEST:
        raise HTTPException(413, "Le chargement dépasse la taille maximale.")
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data;"):
        raise HTTPException(415, "Utilisez un formulaire multipart.")
    if not review_slot.acquire(blocking=False):
        raise HTTPException(429, "Une analyse est déjà en cours. Réessayez dans un instant.")

    started = time.perf_counter()
    try:
        async with request.form(max_files=2, max_fields=2, max_part_size=16384) as form:
            if len(form.multi_items()) != len(form) or any(
                key not in {"titre", "description", "video", "miniature"} for key in form
            ):
                raise HTTPException(422, "Le formulaire contient des champs dupliqués ou inconnus.")
            title = checked_text(form, "titre", 200)
            description = checked_text(form, "description", 3000)
            with tempfile.TemporaryDirectory(prefix="youtube-review-") as temporary:
                scratch = Path(temporary)
                video = await run_in_threadpool(copy_upload, form.get("video"), scratch / "video.mp4", MAX_UPLOAD)
                thumbnail = await run_in_threadpool(
                    copy_upload, form.get("miniature"), scratch / "miniature", MAX_THUMBNAIL
                )
                if not any((title, description, video, thumbnail)):
                    raise HTTPException(422, "Ajoutez un titre, une description ou un fichier.")
                result = await run_in_threadpool(review, title, description, video, thumbnail, publication=True)
        with metric_lock:
            counts["analyses"] += 1
            counts["alertes"] += len(result.alertes)
            counts["analyses_partielles"] += any(check.statut == "indisponible" for check in result.controles)
            for category in {alert.categorie for alert in result.alertes}:
                counts[f"analyses_avec_alerte_{category}"] += 1
            latencies.append(time.perf_counter() - started)
        return result
    except InvalidMedia as error:
        with metric_lock:
            counts["medias_refuses"] += 1
        raise HTTPException(422, str(error)) from error
    except Exception:
        with metric_lock:
            counts["erreurs"] += 1
        raise
    finally:
        review_slot.release()


@app.post("/api/assistant", response_model=Answer, dependencies=auth)
def ask(question: Question):
    return answer(question.question, question.categorie, question.element)


@app.post("/api/avis", status_code=204, dependencies=auth)
def feedback(event: Feedback):
    with metric_lock:
        counts[f"avis_{event.categorie}_{event.choix}"] += 1


@app.get("/api/monitoring", dependencies=auth)
def monitoring():
    with metric_lock:
        return {
            "compteurs": dict(counts),
            "latence_mediane_s": round(median(latencies), 3) if latencies else None,
            "fenetre_latence": len(latencies),
        }
