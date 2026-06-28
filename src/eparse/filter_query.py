from dataclasses import dataclass
from datetime import datetime, timezone

from eparse.duration import cutoff_from_duration, parse_duration


@dataclass
class FilterCriteria:
    published_within: str | None = None
    seller_registered_within: str | None = None
    seller_inactive_before: str | None = None
    max_active_listings: int | None = None
    no_seller_rating: bool = False
    reference_time: datetime | None = None


def build_filter_query(criteria: FilterCriteria) -> tuple[str, list]:
    reference = criteria.reference_time or datetime.now(timezone.utc)
    conditions: list[str] = []
    params: list = []

    if criteria.published_within:
        cutoff = cutoff_from_duration(criteria.published_within, now=reference)
        conditions.append("l.published_at >= ?")
        params.append(cutoff.isoformat())

    if criteria.seller_registered_within:
        cutoff = cutoff_from_duration(criteria.seller_registered_within, now=reference)
        conditions.append("s.created_at >= ?")
        params.append(cutoff.isoformat())

    if criteria.seller_inactive_before:
        inactive_seconds = parse_duration(criteria.seller_inactive_before).total_seconds()
        conditions.append(
            "(julianday(l.published_at) - julianday(s.last_active)) * 86400 >= ?"
        )
        params.append(inactive_seconds)

    if criteria.max_active_listings is not None:
        conditions.append("s.active_listings_count <= ?")
        params.append(criteria.max_active_listings)

    if criteria.no_seller_rating:
        conditions.append("(s.seller_reviews_count IS NULL OR s.seller_reviews_count = 0)")

    where_clause = " AND ".join(conditions) if conditions else "1=1"
    sql = f"""
        SELECT
            l.id AS listing_id,
            l.slug,
            l.title,
            l.published_at,
            l.price_amount,
            l.price_currency,
            l.status,
            l.category,
            l.is_boosted,
            s.id AS seller_id,
            s.created_at AS seller_created_at,
            s.last_active AS seller_last_active,
            s.active_listings_count,
            s.seller_reviews_count,
            s.user_type,
            s.is_identity_verified
        FROM listings l
        JOIN sellers s ON s.id = l.seller_id
        WHERE {where_clause}
        ORDER BY l.published_at DESC
    """
    return sql, params
