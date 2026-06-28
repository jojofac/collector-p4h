import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from eparse.commands.crawl import run_crawl
from eparse.db.repository import Repository
from eparse.duration import cutoff_from_duration
from eparse.models.listing import Listing
from eparse.sources.pets4homes import SerpListing, parse_listing_from_detail, parse_serp_response

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_serp_filters_by_cutoff() -> None:
    data = json.loads((FIXTURES / "serp_page1.json").read_text(encoding="utf-8"))
    listings = parse_serp_response(data)
    # Fixture captured 2026-06-23; anchor "now" so cutoff test stays deterministic.
    reference = datetime(2026, 6, 24, 0, 0, tzinfo=timezone.utc)
    cutoff = cutoff_from_duration("24h", now=reference)
    in_window = [item for item in listings if item.published_at and item.published_at >= cutoff]
    assert in_window


def test_parse_listing_from_detail_fixture() -> None:
    data = json.loads((FIXTURES / "listing_detail.json").read_text(encoding="utf-8"))
    listing, seller = parse_listing_from_detail(data)
    assert listing.id
    assert seller.id == listing.seller_id
    assert seller.created_at is not None


def test_crawl_pipeline_with_mocks(tmp_path: Path) -> None:
    import json
    from datetime import datetime, timedelta, timezone
    from unittest.mock import MagicMock, patch

    from eparse.commands.crawl import run_crawl
    from eparse.db.repository import Repository
    from eparse.models.listing import Listing
    from eparse.sources.pets4homes import SerpListing, parse_listing_from_detail, parse_serp_response

    serp_data = json.loads((FIXTURES / "serp_page1.json").read_text(encoding="utf-8"))
    detail_data = json.loads((FIXTURES / "listing_detail.json").read_text(encoding="utf-8"))
    serp_items = parse_serp_response(serp_data)[:2]
    if len(serp_items) < 2:
        pytest.skip("Need at least 2 SERP listings in fixture")

    now = datetime.now(timezone.utc)
    stub1 = SerpListing(
        id=serp_items[0].id,
        slug=serp_items[0].slug,
        published_at=now - timedelta(hours=1),
        user_id="shared-seller",
        is_boosted=False,
    )
    stub2 = SerpListing(
        id="second-listing-id",
        slug="second-slug",
        published_at=now - timedelta(hours=2),
        user_id="shared-seller",
        is_boosted=False,
    )

    listing1, seller1 = parse_listing_from_detail(detail_data)
    listing2, seller2 = parse_listing_from_detail(detail_data)
    listing2 = Listing(
        id="second-listing-id",
        seller_id=seller2.id,
        slug="second-slug",
        published_at=listing2.published_at,
        status=listing2.status,
        category=listing2.category,
        title="Second listing",
        price_amount=listing2.price_amount,
        price_currency=listing2.price_currency,
        location_json=listing2.location_json,
        attributes_json=listing2.attributes_json,
        raw_json=listing2.raw_json,
        is_boosted=False,
    )

    mock_source = MagicMock()
    mock_source.discover_build_id.return_value = "test-build"
    mock_source.fetch_serp_page.side_effect = lambda _bid, page: (
        [stub1, stub2] if page == 1 else []
    )
    mock_source.fetch_listing_detail.side_effect = [(listing1, seller1), (listing2, seller2)]

    db = tmp_path / "crawl.db"
    with patch("eparse.commands.crawl.Pets4HomesSource", return_value=mock_source), patch(
        "eparse.commands.crawl.HttpClient"
    ):
        run_crawl(since="24h", db=db, delay=0, max_pages=5)

    repo = Repository(db)
    repo.init_db()
    count = repo.connect().execute("SELECT COUNT(*) AS c FROM listings").fetchone()["c"]
    repo.close()
    assert count == 2
    assert mock_source.fetch_listing_detail.call_count == 2


def test_crawl_does_not_stop_when_page_has_old_boosted_listings(tmp_path: Path) -> None:
    """SERP mixes old boosted with fresh regular — must paginate past page 1."""
    now = datetime.now(timezone.utc)
    page1_old = SerpListing(
        id="old-boosted",
        slug="old-slug",
        published_at=now - timedelta(days=60),
        user_id="seller-old",
        is_boosted=True,
    )
    page1_fresh = SerpListing(
        id="fresh-1",
        slug="fresh-slug",
        published_at=now - timedelta(hours=1),
        user_id="seller-1",
        is_boosted=False,
    )
    page2_fresh = SerpListing(
        id="fresh-2",
        slug="fresh-slug-2",
        published_at=now - timedelta(hours=2),
        user_id="seller-2",
        is_boosted=False,
    )

    detail_data = json.loads((FIXTURES / "listing_detail.json").read_text(encoding="utf-8"))
    listing, seller = parse_listing_from_detail(detail_data)

    mock_source = MagicMock()
    mock_source.discover_build_id.return_value = "test-build"
    mock_source.fetch_serp_page.side_effect = lambda _bid, page: {
        1: [page1_old, page1_fresh],
        2: [page2_fresh],
    }.get(page, [])
    mock_source.fetch_listing_detail.side_effect = [
        (
            Listing(
                id="fresh-1",
                seller_id=seller.id,
                slug="fresh-slug",
                published_at=page1_fresh.published_at,
                status="Active",
                category="pets.dogs",
                title="A",
                price_amount=1,
                price_currency="GBP",
                location_json=None,
                attributes_json=None,
                raw_json="{}",
            ),
            seller,
        ),
        (
            Listing(
                id="fresh-2",
                seller_id=seller.id,
                slug="fresh-slug-2",
                published_at=page2_fresh.published_at,
                status="Active",
                category="pets.dogs",
                title="B",
                price_amount=2,
                price_currency="GBP",
                location_json=None,
                attributes_json=None,
                raw_json="{}",
            ),
            seller,
        ),
    ]

    db = tmp_path / "crawl.db"
    with patch("eparse.commands.crawl.Pets4HomesSource", return_value=mock_source), patch(
        "eparse.commands.crawl.HttpClient"
    ):
        run_crawl(since="24h", db=db, delay=0, max_pages=10)

    assert mock_source.fetch_serp_page.call_count == 10
    repo = Repository(db)
    count = repo.connect().execute("SELECT COUNT(*) AS c FROM listings").fetchone()["c"]
    repo.close()
    assert count == 2


def test_crawl_continues_past_empty_serp_page(tmp_path: Path) -> None:
    """Empty SERP page in the middle of a range must not stop pagination."""
    now = datetime.now(timezone.utc)
    page1 = SerpListing(
        id="fresh-1",
        slug="fresh-slug-1",
        published_at=now - timedelta(hours=1),
        user_id="seller-1",
        is_boosted=False,
    )
    page3 = SerpListing(
        id="fresh-2",
        slug="fresh-slug-2",
        published_at=now - timedelta(hours=2),
        user_id="seller-2",
        is_boosted=False,
    )

    detail_data = json.loads((FIXTURES / "listing_detail.json").read_text(encoding="utf-8"))
    listing, seller = parse_listing_from_detail(detail_data)

    mock_source = MagicMock()
    mock_source.discover_build_id.return_value = "test-build"
    mock_source.fetch_serp_page.side_effect = lambda _bid, page: {
        1: [page1],
        3: [page3],
    }.get(page, [])
    mock_source.fetch_listing_detail.side_effect = [
        (
            Listing(
                id="fresh-1",
                seller_id=seller.id,
                slug="fresh-slug-1",
                published_at=page1.published_at,
                status="Active",
                category="pets.dogs",
                title="A",
                price_amount=1,
                price_currency="GBP",
                location_json=None,
                attributes_json=None,
                raw_json="{}",
            ),
            seller,
        ),
        (
            Listing(
                id="fresh-2",
                seller_id=seller.id,
                slug="fresh-slug-2",
                published_at=page3.published_at,
                status="Active",
                category="pets.dogs",
                title="B",
                price_amount=2,
                price_currency="GBP",
                location_json=None,
                attributes_json=None,
                raw_json="{}",
            ),
            seller,
        ),
    ]

    db = tmp_path / "crawl.db"
    with patch("eparse.commands.crawl.Pets4HomesSource", return_value=mock_source), patch(
        "eparse.commands.crawl.HttpClient"
    ):
        run_crawl(since="24h", db=db, delay=0, max_pages=5)

    assert mock_source.fetch_serp_page.call_count == 5
    repo = Repository(db)
    count = repo.connect().execute("SELECT COUNT(*) AS c FROM listings").fetchone()["c"]
    repo.close()
    assert count == 2
