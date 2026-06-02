#!/usr/bin/env python3
"""
Fetch sample data from the EU EPREL Public API.

Reads EPREL_BASE_URL and EPREL_API_KEY from product-agent/.env
Run from product-agent/:

    python tests/fetch_eprel_sample.py

Optional arguments:

    python tests/fetch_eprel_sample.py --category washingmachines2019 --size 3
    python tests/fetch_eprel_sample.py --category refrigeratingappliances2019 --model FF0714WF0GR
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE_URL = "https://eprel.ec.europa.eu/api/products"

# Common EPREL product-group paths (see EPREL public API docs).
SAMPLE_CATEGORIES = (
    "washingmachines2019",
    "refrigeratingappliances2019",
    "dishwashers2019",
    "electronicdisplays",
)


def load_config() -> tuple[str, str]:
    env_path = ROOT / ".env"
    if not env_path.exists():
        print(f"Missing .env at {env_path}", file=sys.stderr)
        sys.exit(1)

    cfg = dotenv_values(env_path)
    base_url = (cfg.get("EPREL_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    api_key = (cfg.get("EPREL_API_KEY") or cfg.get("VECTORSTORE_API_KEY") or "").strip()
    if not api_key:
        print(
            "EPREL_API_KEY is not set in .env — request a key at "
            "https://eprel.ec.europa.eu/screen/requestpublicapikey",
            file=sys.stderr,
        )
        sys.exit(1)
    return base_url, api_key


def eprel_headers(api_key: str) -> dict[str, str]:
    return {
        "User-Agent": "deco-product-agent/1.0 (eprel-test-script)",
        "Accept": "application/json",
        "x-api-key": api_key,
    }


def get_json(
    client: httpx.Client,
    url: str,
    *,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    response = client.get(url, params=params)
    print(f"GET {response.request.url} -> {response.status_code}")
    if response.status_code >= 400:
        print(response.text[:500], file=sys.stderr)
        response.raise_for_status()
    return response.json()


def summarize_hit(hit: dict[str, Any]) -> dict[str, Any]:
    return {
        k: hit.get(k)
        for k in (
            "eprelRegistrationNumber",
            "modelIdentifier",
            "implementingAct",
            "energyClass",
            "energyClassRange",
            "organisation",
        )
        if hit.get(k) is not None
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch sample EPREL API data")
    parser.add_argument(
        "--category",
        default="washingmachines2019",
        help=f"Product group path (e.g. {SAMPLE_CATEGORIES[0]})",
    )
    parser.add_argument("--size", type=int, default=3, help="Number of models to list")
    parser.add_argument(
        "--model",
        dest="model_identifier",
        default="",
        help="Filter list by modelIdentifier (optional)",
    )
    parser.add_argument(
        "--list-categories",
        action="store_true",
        help="Print known sample category paths and exit",
    )
    args = parser.parse_args()

    if args.list_categories:
        print("Sample EPREL category endpoints:")
        for cat in SAMPLE_CATEGORIES:
            print(f"  - {cat}")
        return

    base_url, api_key = load_config()
    list_url = f"{base_url}/{args.category}"
    params: dict[str, Any] = {"size": args.size, "offset": 0}
    if args.model_identifier:
        params["modelIdentifier"] = args.model_identifier

    print(f"Base URL: {base_url}")
    print(f"Category: {args.category}")
    print()

    with httpx.Client(headers=eprel_headers(api_key), timeout=30.0) as client:
        listing = get_json(client, list_url, params=params)

        total = listing.get("size")
        hits = (listing.get("hits") or [])[: args.size]
        print(
            f"\nListing: showing {len(hits)} model(s) "
            f"(registry total size={total})\n"
        )

        summaries = [summarize_hit(h) for h in hits]
        print("=== Summary (first models) ===")
        print(json.dumps(summaries, indent=2, ensure_ascii=False))

        if not hits:
            print("\nNo products returned. Try another --category or --model filter.")
            return

        reg_number = hits[0].get("eprelRegistrationNumber")
        if not reg_number:
            print("\nFirst hit has no eprelRegistrationNumber; skipping detail fetch.")
            return

        detail_url = f"{list_url}/{reg_number}"
        print(f"\n=== Detail for registration {reg_number} ===\n")
        detail = get_json(client, detail_url)
        # Trim very large nested blobs for terminal readability.
        preview = {
            k: detail[k]
            for k in list(detail.keys())[:25]
            if k in detail
        }
        print(json.dumps(preview, indent=2, ensure_ascii=False))
        if len(detail) > len(preview):
            print(f"\n... ({len(detail) - len(preview)} more fields in full response)")


if __name__ == "__main__":
    main()
