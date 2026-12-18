import json
import os
import re
import unicodedata
from functools import lru_cache
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

from sklearn.feature_extraction.text import TfidfVectorizer

from .text_model import DATA

CONTEXT_WORDS = {
    "cela", "cette", "comment", "dans", "dois", "estce", "faire",
    "peut", "peux", "pour", "pourquoi", "quand", "quel", "quelle", "sont",
    "tous", "toute", "une", "youtube", "video", "videos", "avec", "aussi",
}
ALERT_SOURCE = {
    ("langage_grossier", "titre"): "langage-titre",
    ("langage_grossier", "miniature"): "langage-miniature",
    ("violence_visuelle", "miniature"): "violence-miniature",
    ("objet_sensible", "miniature"): "violence-miniature",
}


def keywords(text):
    plain = "".join(
        char for char in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(char)
    )
    return [
        token.rstrip("s") for token in re.findall(r"[a-z]{3,}", plain)
        if token not in CONTEXT_WORDS and len(token.rstrip("s")) >= 3
    ]


@lru_cache(maxsize=1)
def corpus():
    sources = json.loads((DATA / "politiques.json").read_text(encoding="utf-8"))
    vectorizer = TfidfVectorizer(analyzer=keywords)
    matrix = vectorizer.fit_transform(f"{row['titre']} {row['termes']}" for row in sources)
    return sources, vectorizer, matrix


def alert_source(category, element):
    sources, _, _ = corpus()
    fallback = "langage-frequence" if category == "langage_grossier" else "violence-contexte"
    source_id = ALERT_SOURCE.get((category, element), fallback)
    return next(row for row in sources if row["id"] == source_id)


def answer(question, category=None, element=None):
    sources, vectorizer, matrix = corpus()
    question_tokens = set(keywords(question))
    alert_question = not question_tokens.difference({"alert", "alerte", "signale", "signaler", "passage", "regle"})
    if category and alert_question:
        chosen = [alert_source(category, element)]
    else:
        similarities = (matrix @ vectorizer.transform([question]).T).toarray().ravel()
        order = similarities.argsort()[::-1]
        chosen = [sources[index] for index in order[:1] if similarities[index] >= 0.20]
    if not chosen:
        return {
            "reponse": "Je n’ai pas trouvé de source pertinente dans le corpus YouTube de ce projet.",
            "sources": [],
            "mode": "hors_corpus",
        }

    response = chosen[0]["resume"]
    model = os.getenv("OLLAMA_MODEL", "").strip()
    generated = generate_locally(chosen[0]["titre"], response, model) if model else None
    return {
        "reponse": generated or response,
        "sources": [{key: row[key] for key in ("id", "titre", "url", "resume")} for row in chosen],
        "mode": "generatif_local" if generated else "extrait_documentaire",
    }


def generate_locally(topic, evidence, model):
    payload = {
        "model": model,
        "stream": False,
        "system": (
            "Résume les règles YouTube sur le sujet donné en français, en deux phrases maximum. "
            "Fonde ta réponse exclusivement sur le passage documentaire. "
            "Exprime ton incertitude si le passage ne permet pas de répondre."
        ),
        "prompt": json.dumps({"sujet": topic, "passage_documentaire": evidence}, ensure_ascii=False),
        "options": {"temperature": 0, "num_predict": 100, "num_ctx": 1024, "num_thread": 4},
    }
    request = Request(
        os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=45) as response:
            value = json.loads(response.read(65536)).get("response", "").strip()
        return value[:1000] or None
    except (URLError, TimeoutError, ValueError, AttributeError):
        return None
