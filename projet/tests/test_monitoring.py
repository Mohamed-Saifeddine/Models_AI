from app import monitoring


def test_monitoring_persists_and_detects_a_rate_change(monkeypatch, tmp_path):
    monkeypatch.setenv("MONITORING_DB", str(tmp_path / "monitoring.sqlite3"))
    for _ in range(monitoring.WINDOW):
        monitoring.record({"analyses": 1}, duration=1)
    for _ in range(monitoring.WINDOW):
        monitoring.record({"analyses": 1}, duration=2, categories={"objet_sensible"})
    report = monitoring.snapshot()
    assert report["compteurs"]["analyses"] == 40
    assert report["latence_mediane_s"] == 1.5
    assert report["derive"]["statut"] == "variation_detectee"
    item = next(row for row in report["derive"]["indicateurs"] if row["indicateur"] == "objet_sensible")
    assert item["reference"] == 0 and item["recent"] == 1
