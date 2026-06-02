#!/usr/bin/env python3
"""Validate an Exa API key with a minimal search request."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import httpx

DEFAULT_URL = "https://api.exa.ai/search"
DEFAULT_QUERY = "Dyson V15 aspirador review"


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def main() -> int:
    parser = argparse.ArgumentParser(description="Test Exa API key")
    parser.add_argument(
        "--key",
        help="Exa API key (default: EXA_API_KEY from env or product-agent/.env)",
    )
    parser.add_argument("--url", default=os.environ.get("EXA_SEARCH_URL", DEFAULT_URL))
    parser.add_argument("--query", default=DEFAULT_QUERY)
    parser.add_argument("--num-results", type=int, default=3)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    load_dotenv(repo_root / ".env")

    api_key = args.key or os.environ.get("EXA_API_KEY", "")
    if not api_key:
        print("ERROR: No API key. Set EXA_API_KEY in .env or pass --key.", file=sys.stderr)
        return 1

    body = {
        "query": args.query,
        "useAutoprompt": True,
        "numResults": args.num_results,
        "contents": {"text": {"maxCharacters": 500}},
    }

    print(f"POST {args.url}")
    print(f"query: {args.query!r}")
    print(f"key: {api_key[:6]}...{api_key[-4:]}" if len(api_key) > 10 else "key: (set)")

    try:
        response = httpx.post(
            args.url,
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
            },
            json=body,
            timeout=30.0,
        )
    except httpx.RequestError as exc:
        print(f"FAIL: network error — {exc}")
        return 1

    print(f"HTTP {response.status_code}")

    try:
        data = response.json()
    except json.JSONDecodeError:
        print("FAIL: response is not JSON")
        print(response.text[:500])
        return 1

    if response.status_code != 200:
        print("FAIL: Exa rejected the request")
        print(json.dumps(data, indent=2, ensure_ascii=False)[:1000])
        return 1

    results = data.get("results") or []
    print(f"OK: {len(results)} result(s) returned")
    for i, row in enumerate(results[:5], start=1):
        title = (row.get("title") or "(no title)").strip()
        url = (row.get("url") or "").strip()
        print(f"  {i}. {title}")
        print(f"     {url}")

    if not results:
        print("WARN: request succeeded but no results — key works, try another query.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
