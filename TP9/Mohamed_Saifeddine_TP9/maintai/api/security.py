"""Authentification par clé API (en-tête X-API-Key) et rôles : technicien ou admin."""
import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from maintai.config import get_settings


def meme_cle(recue: str, attendue: str) -> bool:
    """Comparaison à durée constante, en octets : compare_digest refuse un texte avec des accents (500 au lieu de 401)."""
    return secrets.compare_digest(recue.encode(), attendue.encode())


def require_api_key(x_api_key: str | None = Header(default=None)) -> str:
    """Refuse la requête si la clé est absente ou fausse ; sinon rend le rôle de la clé."""
    s = get_settings()
    if s.api_key is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="MAINTAI_API_KEY n'est pas configurée sur le serveur",
        )
    # La clé admin d'abord : elle ouvre tout ce qu'ouvre la clé technicien, et le reste
    if x_api_key is not None and s.admin_key is not None and meme_cle(x_api_key, s.admin_key):
        return "admin"
    if x_api_key is not None and meme_cle(x_api_key, s.api_key):
        return "technicien"
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Clé API absente ou invalide")


def require_admin(role: Annotated[str, Depends(require_api_key)]) -> str:
    """Une clé valide ne suffit pas : il faut la clé admin (403 sinon)."""
    if role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Réservé à l'administrateur")
    return role
