#!/usr/bin/env python3
"""Ingest affiliate feed files into PostgreSQL."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_batch
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.parsers import parse_feed_file  # noqa: E402

SCHEMA_PATH = ROOT / "product-agent" / "app" / "services" / "affiliates_schema.sql"

UPSERT_SQL = """
INSERT INTO affiliate_offers (
    product_name, ean, mpn, brand, price, currency,
    affiliate_url, store_name, category, in_stock,
    network, feed_id, source_file
) VALUES (
    %(product_name)s, %(ean)s, %(mpn)s, %(brand)s, %(price)s, %(currency)s,
    %(affiliate_url)s, %(store_name)s, %(category)s, %(in_stock)s,
    %(network)s, %(feed_id)s, %(source_file)s
)
ON CONFLICT (network, affiliate_url) DO UPDATE SET
    product_name = EXCLUDED.product_name,
    ean = EXCLUDED.ean,
    mpn = EXCLUDED.mpn,
    brand = EXCLUDED.brand,
    price = EXCLUDED.price,
    currency = EXCLUDED.currency,
    store_name = EXCLUDED.store_name,
    category = EXCLUDED.category,
    in_stock = EXCLUDED.in_stock,
    feed_id = EXCLUDED.feed_id,
    source_file = EXCLUDED.source_file,
    ingested_at = NOW()
"""


def apply_schema(conn) -> None:
    if not SCHEMA_PATH.exists():
        return
    conn.autocommit = True
    cur = conn.cursor()
    for statement in SCHEMA_PATH.read_text(encoding="utf-8").split(";"):
        stmt = statement.strip()
        if stmt:
            cur.execute(stmt)
    cur.close()
    conn.autocommit = False


def collect_files(data_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(data_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".csv", ".json", ".xml"}:
            files.append(path)
    return files


def main() -> None:
    load_dotenv(ROOT / "product-agent" / ".env")

    parser = argparse.ArgumentParser(description="Ingest affiliate feeds into PostgreSQL")
    parser.add_argument(
        "--data-dir",
        default=os.getenv("AFFILIATES_DATA_DIR", str(ROOT / "data" / "affiliates")),
        help="Directory containing affiliate feed files",
    )
    parser.add_argument(
        "--database-url",
        default=os.getenv("AFFILIATES_DATABASE_URL") or os.getenv("AFFILIATES_DB_URL", "").replace(
            "+asyncpg", ""
        ).replace("postgresql+psycopg2://", "postgresql://"),
        help="PostgreSQL URL (postgresql://user:pass@host:5432/db)",
    )
    parser.add_argument("--batch-size", type=int, default=1000)
    args = parser.parse_args()

    if not args.database_url:
        raise SystemExit("Set AFFILIATES_DATABASE_URL or pass --database-url")

    data_dir = Path(args.data_dir)
    if not data_dir.exists():
        raise SystemExit(f"Data directory not found: {data_dir}")

    files = collect_files(data_dir)
    if not files:
        raise SystemExit(f"No feed files found under {data_dir}")

    conn = psycopg2.connect(args.database_url)
    try:
        apply_schema(conn)
        cur = conn.cursor()
        total = 0

        for file_path in files:
            print(f"Parsing {file_path.name}...", flush=True)
            offers = parse_feed_file(file_path)
            rows = [offer.to_db_row() for offer in offers]
            if not rows:
                print(f"  skipped (0 offers)")
                continue

            execute_batch(cur, UPSERT_SQL, rows, page_size=args.batch_size)
            conn.commit()
            total += len(rows)
            print(f"  upserted {len(rows)} offers")

        cur.execute("SELECT COUNT(*) FROM affiliate_offers")
        count = cur.fetchone()[0]
        print(f"Done. Batch upserted {total} rows. Table total: {count}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
