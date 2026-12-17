"""Exercice 8 : enquête sur data/incident.jsonl (un relevé toutes les 5 minutes, une journée).

Usage : python scripts/incident.py
Affiche les moyennes heure par heure, la part d'alertes, et compare avant / après le changement.
"""
import pandas as pd

FEATURES = ["temperature_c", "vibration_mm_s", "load_pct", "runtime_hours"]

df = pd.read_json("data/incident.jsonl", lines=True)
df["time"] = pd.to_datetime(df["time"])

hourly = df.resample("1h", on="time").agg(
    n=("alert", "size"),
    **{f: (f, "mean") for f in FEATURES},
    proba=("failure_probability", "mean"),
    alertes_pct=("alert", "mean"),
)
hourly["alertes_pct"] = (hourly["alertes_pct"] * 100).round(0)
hourly.index = hourly.index.strftime("%d %H:%M")
print(hourly.round(2).to_string())

print()
for name, part in (
    ("avant 20 h", df[df.time < "2026-11-24T20:00Z"]),
    ("après 21 h", df[df.time >= "2026-11-24T21:00Z"]),
):
    v = part.vibration_mm_s
    print(
        f"{name} : n={len(part)}  vibration moy {v.mean():.2f} σ {v.std():.2f} min {v.min():.2f}"
        f"  | température {part.temperature_c.mean():.2f}  charge {part.load_pct.mean():.2f}"
        f"  | alertes {part.alert.mean():.0%} ({part.alert.sum()})"
    )
