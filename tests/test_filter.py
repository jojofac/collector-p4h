from pathlib import Path

from eparse.commands.filter import run_filter


def test_filter_new_sellers(seeded_db: Path) -> None:
    rows = run_filter(
        db=seeded_db,
        published_within="24h",
        seller_registered_within="7d",
    )
    assert len(rows) == 1
    assert rows[0]["seller_id"] == "new-seller"


def test_filter_no_seller_rating(seeded_db: Path) -> None:
    rows = run_filter(db=seeded_db, no_seller_rating=True)
    assert len(rows) == 1
    assert rows[0]["seller_id"] == "new-seller"


def test_filter_no_matches(seeded_db: Path) -> None:
    rows = run_filter(db=seeded_db, seller_registered_within="1h")
    assert rows == []
