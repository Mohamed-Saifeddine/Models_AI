"""Transport local commun à la recherche documentaire et aux corrections."""
import json
import os
from threading import BoundedSemaphore
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX_RESPONSE = 65536
slot = BoundedSemaphore(1)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def endpoint():
    raw = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    parsed = urlsplit(raw)
    if (parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
            or parsed.username is not None or parsed.password is not None or parsed.path
            or parsed.query or parsed.fragment):
        raise ValueError("Adresse Ollama non autorisée.")
    port = parsed.port or 11434
    if port < 1:
        raise ValueError("Port Ollama invalide.")
    host = "[::1]" if parsed.hostname == "::1" else parsed.hostname
    return f"http://{host}:{port}/api/generate"


def generate(payload, timeout):
    if not slot.acquire(blocking=False):
        return None
    try:
        request = Request(endpoint(), data=json.dumps(payload).encode("utf-8"),
                          headers={"Content-Type": "application/json"})
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            return None
        result = json.loads(raw)
        if not isinstance(result, dict) or not isinstance(result.get("response"), str):
            return None
        return result["response"].strip() or None
    except (URLError, OSError, ValueError, RecursionError):
        return None
    finally:
        slot.release()
