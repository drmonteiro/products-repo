"""Local affiliates data loader from JSON/Excel/CSV/ZIP files."""

from __future__ import annotations

import json
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from rapidfuzz import fuzz

from app.config import Settings, get_settings
from app.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class AffiliateLink:
    product_name: str
    product_ean: str | None
    price: str
    url: str
    store_name: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# Column name aliases for heterogeneous files
NAME_COLUMNS = ("product_name", "name", "title", "produto", "nome")
EAN_COLUMNS = ("product_ean", "ean", "ean_code", "codigo_ean")
PRICE_COLUMNS = ("price", "preco", "preço", "valor")
URL_COLUMNS = ("url", "offer_url", "offerurl", "link")
STORE_COLUMNS = ("store_name", "store", "loja", "retailer")


class AffiliatesDb:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._links: list[AffiliateLink] | None = None

    @property
    def data_dir(self) -> Path:
        return Path(self.settings.affiliates_data_dir)

    def _normalize_row(self, row: dict[str, Any]) -> AffiliateLink | None:
        lower = {str(k).lower().strip(): v for k, v in row.items() if v is not None}

        def pick(candidates: tuple[str, ...]) -> Any:
            for col in candidates:
                if col in lower and str(lower[col]).strip():
                    return lower[col]
            return None

        name = pick(NAME_COLUMNS)
        url = pick(URL_COLUMNS)
        if not name or not url:
            return None

        ean = pick(EAN_COLUMNS)
        price = pick(PRICE_COLUMNS)
        store = pick(STORE_COLUMNS)

        return AffiliateLink(
            product_name=str(name).strip(),
            product_ean=str(ean).strip() if ean else None,
            price=str(price).strip() if price else "",
            url=str(url).strip(),
            store_name=str(store).strip() if store else "Loja",
        )

    def _load_json_file(self, path: Path) -> list[AffiliateLink]:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data if isinstance(data, list) else data.get("offers") or data.get("products") or []
        links: list[AffiliateLink] = []
        for row in rows:
            if isinstance(row, dict):
                link = self._normalize_row(row)
                if link:
                    links.append(link)
        return links

    def _load_tabular_file(self, path: Path) -> list[AffiliateLink]:
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
        else:
            df = pd.read_excel(path)
        links: list[AffiliateLink] = []
        for row in df.to_dict(orient="records"):
            link = self._normalize_row(row)
            if link:
                links.append(link)
        return links

    def _extract_zip(self, path: Path, target_dir: Path) -> None:
        target_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "r") as zf:
            zf.extractall(target_dir)

    def load(self) -> list[AffiliateLink]:
        if self._links is not None:
            return self._links

        links: list[AffiliateLink] = []
        data_dir = self.data_dir
        if not data_dir.exists():
            logger.warning("affiliates_db.missing_dir", path=str(data_dir))
            self._links = links
            return links

        temp_dir = data_dir / "_extracted"
        for path in sorted(data_dir.iterdir()):
            if path.name.startswith(".") or path.name == "_extracted":
                continue
            try:
                if path.suffix.lower() == ".zip":
                    self._extract_zip(path, temp_dir / path.stem)
                elif path.suffix.lower() == ".json":
                    links.extend(self._load_json_file(path))
                elif path.suffix.lower() in (".csv", ".xlsx", ".xls"):
                    links.extend(self._load_tabular_file(path))
            except Exception as exc:
                logger.error("affiliates_db.load_error", file=str(path), error=str(exc))

        if temp_dir.exists():
            for path in sorted(temp_dir.rglob("*")):
                if path.is_file():
                    try:
                        if path.suffix.lower() == ".json":
                            links.extend(self._load_json_file(path))
                        elif path.suffix.lower() in (".csv", ".xlsx", ".xls"):
                            links.extend(self._load_tabular_file(path))
                    except Exception as exc:
                        logger.error("affiliates_db.extracted_error", file=str(path), error=str(exc))

        self._links = links
        logger.info("affiliates_db.loaded", count=len(links))
        return links

    def search(self, query: str, limit: int = 10, min_score: int = 60) -> list[AffiliateLink]:
        links = self.load()
        if not links:
            return []

        scored: list[tuple[int, AffiliateLink]] = []
        query_lower = query.lower()
        for link in links:
            score = max(
                fuzz.partial_ratio(query_lower, link.product_name.lower()),
                fuzz.partial_ratio(query_lower, (link.product_ean or "").lower()),
            )
            if score >= min_score:
                scored.append((score, link))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [link for _, link in scored[:limit]]

    def search_as_dicts(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        return [link.to_dict() for link in self.search(query, limit=limit)]
