SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sellers (
    id TEXT PRIMARY KEY,
    created_at TEXT,
    last_active TEXT,
    active_listings_count INTEGER,
    seller_reviews_count INTEGER,
    seller_reviews_avg REAL,
    user_type TEXT,
    is_identity_verified INTEGER,
    verifications_json TEXT,
    raw_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    exported_at TEXT
);

CREATE TABLE IF NOT EXISTS listings (
    id TEXT PRIMARY KEY,
    seller_id TEXT NOT NULL,
    slug TEXT NOT NULL,
    published_at TEXT,
    status TEXT,
    category TEXT,
    title TEXT,
    price_amount REAL,
    price_currency TEXT,
    location_json TEXT,
    attributes_json TEXT,
    raw_json TEXT NOT NULL,
    is_boosted INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (seller_id) REFERENCES sellers(id)
);

CREATE INDEX IF NOT EXISTS idx_listings_published_at ON listings(published_at);
CREATE INDEX IF NOT EXISTS idx_listings_seller_id ON listings(seller_id);
CREATE INDEX IF NOT EXISTS idx_sellers_created_at ON sellers(created_at);
"""
