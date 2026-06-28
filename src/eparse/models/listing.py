from dataclasses import dataclass
from datetime import datetime


@dataclass
class Listing:
    id: str
    seller_id: str
    slug: str
    published_at: datetime | None
    status: str | None
    category: str | None
    title: str | None
    price_amount: float | None
    price_currency: str | None
    location_json: str | None
    attributes_json: str | None
    raw_json: str
    is_boosted: bool = False
