"""Stockage local des métriques agrégées et surveillance des variations."""
import json
import logging
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import median

from .text_model import ROOT

LOGGER = logging.getLogger("uvicorn.error")
CATEGORIES = ("langage_grossier", "violence_visuelle", "objet_sensible")
WINDOW = 20
DRIFT_LIMIT = 0.25


def connection():
    path = Path(os.getenv("MONITORING_DB", str(ROOT / "stockage" / "monitoring.sqlite3")))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS analyses (
            id INTEGER PRIMARY KEY, duration REAL NOT NULL, partial INTEGER NOT NULL, categories TEXT NOT NULL
        )""")
        return db
    except Exception:
        db.close()
        raise


def record(increments, *, duration=None, partial=False, categories=()):
    try:
        with closing(connection()) as db, db:
            db.executemany(
                """INSERT INTO counters(name,value) VALUES (?,?)
                ON CONFLICT(name) DO UPDATE SET value=value+excluded.value""",
                increments.items(),
            )
            if duration is not None:
                db.execute("INSERT INTO analyses(duration,partial,categories) VALUES (?,?,?)",
                           (duration, int(partial), json.dumps(sorted(categories))))
                db.execute("DELETE FROM analyses WHERE id <= (SELECT MAX(id)-100 FROM analyses)")
        LOGGER.info("Métriques enregistrées : %s", ", ".join(increments))
    except (OSError, sqlite3.Error):
        LOGGER.exception("Stockage des métriques indisponible")


def drift(rows):
    result = {"statut": "données_insuffisantes", "taille_fenetre": WINDOW,
              "seuil_ecart": DRIFT_LIMIT, "indicateurs": []}
    if len(rows) < 2 * WINDOW:
        return result
    recent, reference = rows[:WINDOW], rows[WINDOW:2 * WINDOW]
    indicators = []
    for key in (*CATEGORIES, "analyses_partielles"):
        def rate(window):
            if key == "analyses_partielles":
                return sum(partial for _, partial, _ in window) / WINDOW
            return sum(key in json.loads(categories) for _, _, categories in window) / WINDOW

        current, previous = rate(recent), rate(reference)
        indicators.append({"indicateur": key, "reference": previous, "recent": current,
                           "ecart": round(current - previous, 3),
                           "variation": abs(current - previous) >= DRIFT_LIMIT})
    result["indicateurs"] = indicators
    result["statut"] = "variation_detectee" if any(row["variation"] for row in indicators) else "stable"
    return result


def snapshot():
    with closing(connection()) as db:
        counts = dict(db.execute("SELECT name,value FROM counters"))
        rows = db.execute("SELECT duration,partial,categories FROM analyses ORDER BY id DESC LIMIT 100").fetchall()
    return {
        "compteurs": counts,
        "latence_mediane_s": round(median(row[0] for row in rows), 3) if rows else None,
        "fenetre_latence": len(rows),
        "derive": drift(rows),
    }
