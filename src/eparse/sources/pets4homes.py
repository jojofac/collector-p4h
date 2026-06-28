import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from eparse.config import BASE_URL
from eparse.http import HttpClient
from eparse.models.listing import Listing
from eparse.models.seller import Seller


class BuildIdNotFoundError(RuntimeError):
    pass


@dataclass
class SerpListing:
    id: str
    slug: str
    published_at: datetime | None
    user_id: str
    is_boosted: bool


def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    return datetime.fromisoformat(normalized)


def extract_build_id(html: str) -> str:
    match = re.search(r'"buildId":"([^"]+)"', html)
    if match:
        return match.group(1)
    match = re.search(
        r'<script id="__NEXT_DATA__"[^>]*>(\{.*?\})</script>',
        html,
        re.DOTALL,
    )
    if match:
        data = json.loads(match.group(1))
        build_id = data.get("buildId")
        if build_id:
            return build_id
    raise BuildIdNotFoundError("Could not find Next.js buildId in page HTML")


def serp_url(build_id: str, page: int) -> str:
    return (
        f"{BASE_URL}/_next/data/{build_id}/sale/pets.json"
        f"?page={page}&type=sale&category=pets"
    )


def detail_url(build_id: str, slug: str) -> str:
    return f"{BASE_URL}/_next/data/{build_id}/classifieds/{slug}.json"


def parse_serp_response(data: dict) -> list[SerpListing]:
    page_props = data.get("pageProps", {})
    listings: list[SerpListing] = []
    seen_ids: set[str] = set()

    for is_boosted, key in ((False, "regularListings"), (True, "boostedListings")):
        for item in page_props.get(key, []) or []:
            listing_id = item.get("id")
            slug = item.get("slug")
            if not listing_id or not slug:
                continue
            if listing_id in seen_ids:
                continue
            seen_ids.add(listing_id)
            user = item.get("user") or {}
            user_id = user.get("id")
            if not user_id:
                continue
            listings.append(
                SerpListing(
                    id=listing_id,
                    slug=slug,
                    published_at=parse_iso_datetime(item.get("publishedAt")),
                    user_id=user_id,
                    is_boosted=is_boosted,
                )
            )
    return listings


def parse_seller_from_detail(user_data: dict) -> Seller:
    verifications = user_data.get("verifications")
    general = user_data.get("generalInformations") or {}
    user_type = (general.get("userType") or {}).get("type")
    return Seller(
        id=user_data["id"],
        created_at=parse_iso_datetime(user_data.get("createdAt")),
        last_active=parse_iso_datetime(user_data.get("lastActive")),
        active_listings_count=user_data.get("activeListingsCount"),
        seller_reviews_count=user_data.get("sellerReviewsCount"),
        seller_reviews_avg=user_data.get("sellerReviewsAverageRating"),
        user_type=user_type,
        is_identity_verified=user_data.get("isUserIdentityVerified"),
        verifications_json=json.dumps(verifications) if verifications is not None else None,
        raw_json=json.dumps(user_data),
    )


def parse_listing_from_detail(data: dict, is_boosted: bool = False) -> tuple[Listing, Seller]:
    listing_data = data.get("pageProps", {}).get("listing")
    if not listing_data:
        raise ValueError("Listing detail response missing pageProps.listing")

    user_data = listing_data.get("user") or {}
    seller = parse_seller_from_detail(user_data)

    general = listing_data.get("generalInformation") or {}
    price = general.get("price") or {}
    location = listing_data.get("locationV3")
    attributes = listing_data.get("attributes")

    listing = Listing(
        id=listing_data["id"],
        seller_id=seller.id,
        slug=listing_data.get("slug", ""),
        published_at=parse_iso_datetime(listing_data.get("publishedAt")),
        status=listing_data.get("status"),
        category=listing_data.get("category"),
        title=general.get("title"),
        price_amount=price.get("amount"),
        price_currency=price.get("currency"),
        location_json=json.dumps(location) if location is not None else None,
        attributes_json=json.dumps(attributes) if attributes is not None else None,
        raw_json=json.dumps(listing_data),
        is_boosted=is_boosted,
    )
    return listing, seller


class Pets4HomesSource:
    def __init__(self, http: HttpClient) -> None:
        self.http = http

    def discover_build_id(self) -> str:
        response = self.http.get(f"{BASE_URL}/sale/pets/")
        response.raise_for_status()
        return extract_build_id(response.text)

    def fetch_serp_page(self, build_id: str, page: int) -> list[SerpListing]:
        data = self.http.get_json(serp_url(build_id, page))
        return parse_serp_response(data)

    def fetch_listing_detail(self, build_id: str, slug: str, *, is_boosted: bool = False) -> tuple[Listing, Seller]:
        data = self.http.get_json(detail_url(build_id, slug))
        return parse_listing_from_detail(data, is_boosted=is_boosted)
