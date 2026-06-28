from typing import Protocol

from eparse.models.listing import Listing


class SerpListingStub:
    id: str
    slug: str
    published_at: object
    user_id: str
    is_boosted: bool


class MarketplaceSource(Protocol):
    def discover_build_id(self) -> str: ...

    def fetch_serp_page(self, build_id: str, page: int) -> list[SerpListingStub]: ...

    def fetch_listing_detail(self, build_id: str, slug: str) -> tuple[Listing, object]: ...
