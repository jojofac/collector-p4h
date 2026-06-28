from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from eparse.db.repository import Repository
from eparse.models.listing import Listing
from eparse.models.seller import Seller


@pytest.fixture
def seeded_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "filter.db"
    repo = Repository(db_path)
    repo.init_db()
    now = datetime.now(timezone.utc)

    new_seller = Seller(
        id="new-seller",
        created_at=now - timedelta(days=2),
        last_active=now - timedelta(hours=1),
        active_listings_count=1,
        seller_reviews_count=None,
        seller_reviews_avg=None,
        user_type="Individual",
        is_identity_verified=True,
        verifications_json=None,
        raw_json="{}",
    )
    old_seller = Seller(
        id="old-seller",
        created_at=now - timedelta(days=400),
        last_active=now - timedelta(days=200),
        active_listings_count=5,
        seller_reviews_count=10,
        seller_reviews_avg=4.5,
        user_type="Breeder",
        is_identity_verified=True,
        verifications_json=None,
        raw_json="{}",
    )
    repo.upsert_seller(new_seller)
    repo.upsert_seller(old_seller)

    repo.upsert_listing(
        Listing(
            id="listing-new",
            seller_id="new-seller",
            slug="slug-new",
            published_at=now - timedelta(hours=6),
            status="Active",
            category="pets.dogs",
            title="New seller listing",
            price_amount=500,
            price_currency="GBP",
            location_json=None,
            attributes_json=None,
            raw_json="{}",
        )
    )
    repo.upsert_listing(
        Listing(
            id="listing-old",
            seller_id="old-seller",
            slug="slug-old",
            published_at=now - timedelta(hours=6),
            status="Active",
            category="pets.dogs",
            title="Old seller listing",
            price_amount=700,
            price_currency="GBP",
            location_json=None,
            attributes_json=None,
            raw_json="{}",
        )
    )
    repo.close()
    return db_path
