"""Shared parsing utilities."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation


def clean_ean(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = re.sub(r"\D", "", str(raw).strip())
    if not digits:
        return None
    if len(digits) > 13:
        digits = digits[-13:]
    if len(digits) not in (8, 12, 13, 14):
        return None
    return digits


def parse_price(raw: str | float | int | None) -> Decimal | None:
    if raw is None or raw == "":
        return None
    text = str(raw).strip()
    text = re.sub(r"[^\d,.\-]", "", text.replace(",", "."))
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def parse_in_stock(raw: str | int | None) -> bool | None:
    if raw is None or raw == "":
        return None
    value = str(raw).strip().lower()
    if value in {"1", "true", "yes", "in_stock", "in stock"}:
        return True
    if value in {"0", "false", "no", "out of stock", "out_of_stock"}:
        return False
    return None
