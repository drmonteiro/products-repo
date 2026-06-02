"""Affiliate field normalization."""

from __future__ import annotations

import re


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
