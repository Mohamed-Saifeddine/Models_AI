"""Mesures locales des exercices 1 à 4. Les variantes gardent le contrat du sprint intact."""

import json
import re
import time
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from maintai.llm import Incident, extraire_incident, ollama

MESSAGES = Path("messages.txt").read_text(encoding="utf8").splitlines()
Symptome = Incident.model_fields["symptome"].annotation


class Plusieurs(BaseModel):
    machine: str
    symptomes: list[Symptome] = Field(min_length=1)
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


class Limite(Plusieurs):
    symptomes: list[Symptome] = Field(min_length=1, max_length=3)


def nettoyer(brut):
    bloc = re.fullmatch(
        r"\s*```(?:json)?\s*(.*?)\s*```\s*", brut, re.DOTALL | re.IGNORECASE
    )
    return bloc[1] if bloc else brut.strip()


def controle(modele, texte):
    try:
        modele.model_validate_json(texte)
        return True
    except ValidationError:
        return False


def consigne(message):
    textes = []

    def capturer(prompt):
        textes.append(prompt)
        return '{"machine":"test","symptome":"autre","urgence":1}'

    extraire_incident(message, capturer)
    return textes[0]


def mesurer(listes_seules=False):
    for mode, modele, temp, messages in [
        ("libre", None, 0, MESSAGES),
        ("T0", Incident, 0, MESSAGES[:1] * 5),
        ("T1", Incident, 1, MESSAGES[:1] * 5),
        ("liste", Plusieurs, 0, MESSAGES),
        ("max3", Limite, 0, MESSAGES),
    ]:
        if listes_seules and modele not in (Plusieurs, Limite):
            continue
        for i, msg in enumerate(messages, 1):
            prompt = consigne(msg)
            if modele in (Plusieurs, Limite):
                prompt = prompt.replace("symptome,", "symptomes (liste),")
            debut = time.perf_counter()
            brut = (
                ollama(prompt, modele.model_json_schema(), temp,
                       num_predict=128 if modele in (Plusieurs, Limite) else None)
                if modele
                else ollama(prompt)
            )
            ligne = {
                "mode": mode,
                "essai": i,
                "secondes": round(time.perf_counter() - debut, 2),
                "brut": brut,
                "valide": controle(modele or Incident, brut),
                "nettoye": controle(modele or Incident, nettoyer(brut)),
            }
            print(json.dumps(ligne, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    import sys
    mesurer("--listes" in sys.argv)
