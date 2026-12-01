"""Évalue une référence par mots-clés sur le jeu pilote textuel."""

import argparse
import json
import re
from pathlib import Path


DEFAULT_DATASET = Path(__file__).parent / "donnees" / "pilote-texte.jsonl"
KEYWORDS = re.compile(r"\b(?:merde|putain|connerie|conneries)\b", re.IGNORECASE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", nargs="?", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args()

    with args.dataset.open(encoding="utf-8") as stream:
        records = [json.loads(line) for line in stream if line.strip()]
    if not records:
        parser.error("Le jeu de données est vide.")

    true_positives = false_positives = false_negatives = true_negatives = 0
    for record in records:
        predicted = bool(KEYWORDS.search(record["texte"]))
        expected = record["a_signaler"]
        if predicted and expected:
            true_positives += 1
        elif predicted:
            false_positives += 1
        elif expected:
            false_negatives += 1
        else:
            true_negatives += 1
        if predicted != expected:
            print(f"Erreur sur {record['id']} ({record['element']})")

    predicted_positives = true_positives + false_positives
    actual_positives = true_positives + false_negatives
    precision = true_positives / predicted_positives if predicted_positives else 0.0
    recall = true_positives / actual_positives if actual_positives else 0.0
    f1_denominator = predicted_positives + actual_positives
    f1 = 2 * true_positives / f1_denominator if f1_denominator else 0.0

    print(f"Exemples : {len(records)}")
    print(f"VP={true_positives} FP={false_positives} FN={false_negatives} VN={true_negatives}")
    print(f"Précision : {precision:.1%} | Rappel : {recall:.1%} | F1 : {f1:.1%}")


if __name__ == "__main__":
    main()
