"""Affiliate feed parsers."""

from pathlib import Path

from scripts.parsers.awin_csv import parse_awin_csv
from scripts.parsers.models import AffiliateOffer
from scripts.parsers.tradedoubler_json import parse_tradedoubler_json
from scripts.parsers.tradetracker_xml import parse_tradetracker_xml


def parse_feed_file(path: Path) -> list[AffiliateOffer]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return parse_awin_csv(path)
    if suffix == ".json":
        return parse_tradedoubler_json(path)
    if suffix == ".xml":
        return parse_tradetracker_xml(path)
    return []
