import json
from pathlib import Path

from eparse.commands.filter import run_filter


def test_export_json(seeded_db: Path, tmp_path: Path) -> None:
    out = tmp_path / "out.json"
    rows = run_filter(db=seeded_db, no_seller_rating=True)
    assert rows
    out.write_text(json.dumps([dict(r) for r in rows], indent=2), encoding="utf-8")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert isinstance(data, list)
    assert data[0]["seller_id"] == "new-seller"


def test_export_csv(seeded_db: Path, tmp_path: Path) -> None:
    out = tmp_path / "out.csv"
    # invoke logic directly
    import csv

    rows = run_filter(db=seeded_db, no_seller_rating=True)
    records = [dict(row) for row in rows]
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    text = out.read_text(encoding="utf-8")
    assert "seller_id" in text
    assert "new-seller" in text
