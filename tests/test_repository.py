import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from eparse.db.repository import Repository
from eparse.models.listing import Listing
from eparse.models.seller import Seller

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test.db"


@pytest.fixture
def repo(db_path: Path) -> Repository:
    repository = Repository(db_path)
    repository.init_db()
    yield repository
    repository.close()


def _sample_seller(seller_id: str = "seller-1") -> Seller:
    now = datetime.now(timezone.utc)
    return Seller(
        id=seller_id,
        created_at=now - timedelta(days=3),
        last_active=now - timedelta(hours=2),
        active_listings_count=1,
        seller_reviews_count=None,
        seller_reviews_avg=None,
        user_type="Individual",
        is_identity_verified=True,
        verifications_json='{"email": true}',
        raw_json='{"id": "seller-1"}',
    )


def _sample_listing(listing_id: str = "listing-1", seller_id: str = "seller-1", price: float = 100.0) -> Listing:
    now = datetime.now(timezone.utc)
    return Listing(
        id=listing_id,
        seller_id=seller_id,
        slug="test-slug",
        published_at=now - timedelta(hours=1),
        status="Active",
        category="pets.dogs",
        title="Test listing",
        price_amount=price,
        price_currency="GBP",
        location_json='{"postalTown": "London"}',
        attributes_json="[]",
        raw_json='{"id": "listing-1"}',
        is_boosted=False,
    )


def test_insert_seller_and_listing(repo: Repository) -> None:
    seller = _sample_seller()
    listing = _sample_listing()
    repo.upsert_seller(seller)
    repo.upsert_listing(listing)
    row = repo.get_listing("listing-1")
    assert row is not None
    assert row["title"] == "Test listing"
    assert row["price_amount"] == 100.0


def test_upsert_listing_updates_price(repo: Repository) -> None:
    seller = _sample_seller()
    repo.upsert_seller(seller)
    repo.upsert_listing(_sample_listing(price=100.0))
    repo.upsert_listing(_sample_listing(price=150.0))
    row = repo.get_listing("listing-1")
    assert row is not None
    assert row["price_amount"] == 150.0


def test_upsert_seller_null_reviews(repo: Repository) -> None:
    seller = _sample_seller()
    seller.seller_reviews_count = None
    repo.upsert_seller(seller)
    row = repo.connect().execute("SELECT seller_reviews_count FROM sellers WHERE id = ?", ("seller-1",)).fetchone()
    assert row["seller_reviews_count"] is None
