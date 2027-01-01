import tempfile
import threading
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBearer
from fastapi.exceptions import RequestValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.datastructures import UploadFile
from starlette.staticfiles import StaticFiles

from .assistant import answer
from .media import InvalidMedia
from . import monitoring as metrics
from .detection_v2 import analyse_publication
from .correction import CorrectionRequest, Proposal, propose
from .schemas import Answer, Feedback, PublicationReview, Question
from .text_model import ROOT
from .security import AccessControl, SecurityMiddleware, MAX_REQUEST, MAX_UPLOAD, MAX_THUMBNAIL

WEB = ROOT / "web"
app = FastAPI(title="Vérification YouTube", version="0.1.0", description=(
    "Aide à la relecture de vidéos en français. Les analyses produisent des alertes à vérifier."
))
app.mount("/assets", StaticFiles(directory=WEB), name="assets")
access = AccessControl()
app.add_middleware(SecurityMiddleware, control=access)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"], www_redirect=False)
auth = [Depends(HTTPBearer())]
review_slot = threading.BoundedSemaphore(1)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, error):
    # Ne pas renvoyer les champs soumis ni des extraits du contenu dans les erreurs.
    return JSONResponse({"detail": "Champs invalides. Vérifiez les valeurs et les limites."}, status_code=422)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(WEB / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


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
    with path.open("xb") as target:
        remaining = limit
        while chunk := upload.file.read(64 * 1024):
            remaining -= len(chunk)
            if remaining < 0:
                raise HTTPException(413, "Fichier trop volumineux.")
            target.write(chunk)
    return path


UPLOAD_SCHEMA = {
    "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "properties": {
            "titre": {"type": "string", "maxLength": 200},
            "description": {"type": "string", "maxLength": 3000},
            "langue": {"type": "string", "enum": ["fr", "ar", "auto"], "default": "fr"},
            "video": {"type": "string", "format": "binary", "description": "MP4, 30 Mio, 60 secondes"},
            "miniature": {"type": "string", "format": "binary", "description": "PNG, JPEG, WebP, 5 Mio"},
        },
    }}}},
}


@app.post("/api/analyser", response_model=PublicationReview, dependencies=auth, openapi_extra=UPLOAD_SCHEMA)
async def analyze(request: Request):
    if not review_slot.acquire(blocking=False):
        raise HTTPException(429, "Une analyse est déjà en cours. Réessayez dans un instant.")

    started = time.perf_counter()
    try:
        async with request.form(max_files=2, max_fields=3, max_part_size=16384) as form:
            if len(form.multi_items()) != len(form) or any(
                key not in {"titre", "description", "video", "miniature", "langue"} for key in form
            ):
                raise HTTPException(422, "Le formulaire contient des champs dupliqués ou inconnus.")
            language = checked_text(form, "langue", 4) or "fr"
            if language not in ("fr", "ar", "auto"):
                raise HTTPException(422, "Langue audio invalide.")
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
                result = await run_in_threadpool(
                    analyse_publication, title, description, video, thumbnail, None if language == "auto" else language
                )
        categories = {alert.categorie for alert in result.alertes}
        partial = any(check.statut == "indisponible" for check in result.controles)
        metrics.record({"analyses": 1, "alertes": len(result.alertes), "analyses_partielles": int(partial),
                        **{f"analyses_avec_alerte_{category}": 1 for category in categories}},
                       duration=time.perf_counter() - started, partial=partial, categories=categories)
        return result
    except InvalidMedia as error:
        metrics.record({"medias_refuses": 1})
        raise HTTPException(422, str(error)) from error
    except Exception:
        metrics.record({"erreurs": 1})
        raise
    finally:
        review_slot.release()


@app.post("/api/assistant", response_model=Answer, dependencies=auth)
def ask(question: Question):
    return answer(question.question, question.categorie, question.element)


@app.post("/api/correction", response_model=Proposal, dependencies=auth)
def correction(request: CorrectionRequest):
    return propose(request)


@app.post("/api/avis", status_code=204, dependencies=auth)
def feedback(event: Feedback):
    metrics.record({f"avis_{event.categorie}_{event.choix}": 1})


@app.get("/api/monitoring", dependencies=auth)
def monitoring():
    return {**metrics.snapshot(), "securite": access.snapshot()}
