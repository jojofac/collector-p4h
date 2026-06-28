import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from eparse.db.schema import SCHEMA_SQL
from eparse.models.listing import Listing
from eparse.models.seller import Seller


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dt_to_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


class Repository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._conn: sqlite3.Connection | None = None

    def connect(self) -> sqlite3.Connection:
        if self._conn is None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(self.db_path, timeout=30.0)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA busy_timeout=30000")
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def init_db(self) -> None:
        conn = self.connect()
        conn.executescript(SCHEMA_SQL)
        seller_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(sellers)").fetchall()
        }
        if "exported_at" not in seller_columns:
            conn.execute("ALTER TABLE sellers ADD COLUMN exported_at TEXT")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sellers_exported_at ON sellers(exported_at)"
        )
        conn.commit()

    def upsert_seller(self, seller: Seller) -> None:
        conn = self.connect()
        now = _utc_now_iso()
        conn.execute(
            """
            INSERT INTO sellers (
                id, created_at, last_active, active_listings_count,
                seller_reviews_count, seller_reviews_avg, user_type,
                is_identity_verified, verifications_json, raw_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                created_at = excluded.created_at,
                last_active = excluded.last_active,
                active_listings_count = excluded.active_listings_count,
                seller_reviews_count = excluded.seller_reviews_count,
                seller_reviews_avg = excluded.seller_reviews_avg,
                user_type = excluded.user_type,
                is_identity_verified = excluded.is_identity_verified,
                verifications_json = excluded.verifications_json,
                raw_json = excluded.raw_json,
                updated_at = excluded.updated_at,
                exported_at = sellers.exported_at
            """,
            (
                seller.id,
                _dt_to_iso(seller.created_at),
                _dt_to_iso(seller.last_active),
                seller.active_listings_count,
                seller.seller_reviews_count,
                seller.seller_reviews_avg,
                seller.user_type,
                int(seller.is_identity_verified) if seller.is_identity_verified is not None else None,
                seller.verifications_json,
                seller.raw_json,
                now,
            ),
        )
        conn.commit()

    def upsert_listing(self, listing: Listing) -> None:
        conn = self.connect()
        now = _utc_now_iso()
        conn.execute(
            """
            INSERT INTO listings (
                id, seller_id, slug, published_at, status, category,
                title, price_amount, price_currency, location_json,
                attributes_json, raw_json, is_boosted, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                seller_id = excluded.seller_id,
                slug = excluded.slug,
                published_at = excluded.published_at,
                status = excluded.status,
                category = excluded.category,
                title = excluded.title,
                price_amount = excluded.price_amount,
                price_currency = excluded.price_currency,
                location_json = excluded.location_json,
                attributes_json = excluded.attributes_json,
                raw_json = excluded.raw_json,
                is_boosted = excluded.is_boosted,
                updated_at = excluded.updated_at
            """,
            (
                listing.id,
                listing.seller_id,
                listing.slug,
                _dt_to_iso(listing.published_at),
                listing.status,
                listing.category,
                listing.title,
                listing.price_amount,
                listing.price_currency,
                listing.location_json,
                listing.attributes_json,
                listing.raw_json,
                int(listing.is_boosted),
                now,
            ),
        )
        conn.commit()

    def get_listing(self, listing_id: str) -> sqlite3.Row | None:
        conn = self.connect()
        row = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        return row

    def query_filtered(self, sql: str, params: tuple) -> list[sqlite3.Row]:
        conn = self.connect()
        return list(conn.execute(sql, params).fetchall())

    def mark_sellers_exported(self, seller_ids: list[str]) -> int:
        if not seller_ids:
            return 0
        conn = self.connect()
        now = _utc_now_iso()
        conn.executemany(
            "UPDATE sellers SET exported_at = ? WHERE id = ?",
            [(now, seller_id) for seller_id in seller_ids],
        )
        conn.commit()
        return len(seller_ids)
