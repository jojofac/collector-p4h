from dataclasses import dataclass
from datetime import datetime


@dataclass
class Seller:
    id: str
    created_at: datetime | None
    last_active: datetime | None
    active_listings_count: int | None
    seller_reviews_count: int | None
    seller_reviews_avg: float | None
    user_type: str | None
    is_identity_verified: bool | None
    verifications_json: str | None
    raw_json: str
