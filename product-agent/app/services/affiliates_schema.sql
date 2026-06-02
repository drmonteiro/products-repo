-- PostgreSQL schema for normalized affiliate offers
-- Run once: psql $DATABASE_URL -f app/services/affiliates_schema.sql

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS affiliate_offers (
    id              BIGSERIAL PRIMARY KEY,
    product_name    TEXT NOT NULL,
    ean             VARCHAR(20),
    mpn             VARCHAR(100),
    brand           VARCHAR(200),
    price           NUMERIC(10, 2),
    currency        VARCHAR(3) NOT NULL DEFAULT 'EUR',
    affiliate_url   TEXT NOT NULL,
    store_name      TEXT NOT NULL,
    category        TEXT,
    in_stock        BOOLEAN,
    network         VARCHAR(50) NOT NULL,
    feed_id         VARCHAR(100),
    source_file     TEXT,
    ingested_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (network, affiliate_url)
);

CREATE INDEX IF NOT EXISTS idx_affiliate_offers_ean
    ON affiliate_offers (ean)
    WHERE ean IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_affiliate_offers_brand
    ON affiliate_offers (brand)
    WHERE brand IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_affiliate_offers_name_trgm
    ON affiliate_offers
    USING gin (product_name gin_trgm_ops);

CREATE INDEX IF NOT EXISTS idx_affiliate_offers_store
    ON affiliate_offers (store_name);
