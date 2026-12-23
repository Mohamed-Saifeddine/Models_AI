import pytest
from pydantic import ValidationError

from comparaison import chercher_mots
from experiences import Limite, Plusieurs, nettoyer
from maintai.llm import extraire_incident
from maintai.rag.index import decouper


def test_forme_seule_ne_detecte_pas_machine_inventee():
    def faux_llm(_):
        return '{"machine":"C2","symptome":"bruit","urgence":1}'

    incident = extraire_incident("La presse 3 chauffe", faux_llm)
    assert incident.urgence in (1, 2, 3)
    assert incident.machine == "C2"  # accepté bien que le texte parle de la presse


def test_bloc_json_du_faux_llm():
    def faux_llm(_):
        return '```json\n{"machine":"C2","symptome":"bruit","urgence":1}\n```'

    assert extraire_incident("bruit C2", lambda p: nettoyer(faux_llm(p))).machine == "C2"
    assert nettoyer("avant ```json {} ```") == "avant ```json {} ```"


def test_limites_liste():
    donnees = {"machine": "P3", "urgence": 3}
    assert Limite(**donnees, symptomes=["vibration", "bruit"]).urgence == 3
    for valeurs in ([], ["inconnu"], ["bruit"] * 4):
        with pytest.raises(ValidationError):
            Limite(**donnees, symptomes=valeurs)
    assert len(Plusieurs(**donnees, symptomes=["bruit"] * 4).symptomes) == 4


def test_mots_distincts_et_accents():
    extraits = [{"texte": "les les moteur"}, {"texte": "ARRÊT du moteur"}]
    assert chercher_mots("Les arrêts ? arrêt moteur moteur", extraits, 1)[0]["score"] == 2


def test_fin_exacte_et_texte_vide():
    assert decouper("a b c d", 3, 2) == ["a b c", "b c d"]
    assert decouper("") == []
