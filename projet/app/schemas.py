from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["langage_grossier", "violence_visuelle", "objet_sensible"]
Element = Literal["titre", "description", "miniature", "image_vidéo", "audio"]


class Alert(BaseModel):
    categorie: Category
    element: Element
    debut_s: float | None = None
    fin_s: float | None = None
    score: float
    preuve: str
    contexte: Literal["ordinaire_possible"] | None = None


class Check(BaseModel):
    nom: str
    statut: Literal["analysé", "non_fourni", "indisponible"]
    note: str | None = None


class Review(BaseModel):
    alertes: list[Alert]
    controles: list[Check]
    duree_s: float | None = None


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    categorie: Category | None = None
    element: Element | None = None


class Source(BaseModel):
    id: str
    titre: str
    url: str
    resume: str


class ObjectBox(BaseModel):
    classe: Literal["couteau", "ciseaux"]
    confiance: float
    cadre: tuple[float, float, float, float]


class PublicationAlert(Alert):
    source: Source
    statut: Literal["à vérifier"] = "à vérifier"
    image_jpeg_base64: str | None = None
    image_seconde: float | None = None
    objets: list[ObjectBox] = Field(default_factory=list)


class PublicationReview(Review):
    alertes: list[PublicationAlert]


class Answer(BaseModel):
    reponse: str
    sources: list[Source]
    mode: Literal["hors_corpus", "extrait_documentaire", "generatif_local"]


class Feedback(BaseModel):
    categorie: Category
    choix: Literal["confirmée", "écartée"]
