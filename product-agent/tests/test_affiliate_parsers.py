"""Tests for affiliate feed parsers."""

from pathlib import Path

from scripts.parsers.awin_csv import parse_awin_csv
from scripts.parsers.tradedoubler_json import parse_tradedoubler_json

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "affiliates" / "OneDrive_1_21-05-2026"


def test_parse_awin_csv_dyson():
    path = DATA_DIR / "122552-112477-pt_PT-Predeterminado.csv"
    if not path.exists():
        return
    offers = parse_awin_csv(path)
    assert len(offers) > 0
    assert offers[0].network == "awin"
    assert offers[0].affiliate_url.startswith("http")
    assert "Dyson" in offers[0].product_name or offers[0].brand == "Dyson"


def test_parse_tradedoubler_aeg():
    path = DATA_DIR / "AEG.json"
    if not path.exists():
        return
    offers = parse_tradedoubler_json(path)
    assert len(offers) > 0
    assert offers[0].network == "tradedoubler"
    assert offers[0].ean
    assert "tradedoubler.com" in offers[0].affiliate_url or "aeg.com" in offers[0].affiliate_url
