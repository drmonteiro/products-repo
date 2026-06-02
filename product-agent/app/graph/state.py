"""Shared graph state definition."""

from typing import Any, Optional, TypedDict


class ProductState(TypedDict):
    # Input
    query: str
    intent: str  # product_info, comparison, reviews, general

    # Classification
    is_energy_product: Optional[bool]

    # Ollie (path 1)
    ollie_found: bool
    ollie_data: Optional[dict[str, Any]]

    # EPREL (path 2)
    eprel_found: bool
    eprel_data: Optional[dict[str, Any]]

    # GFK (path 3)
    gfk_found: bool
    gfk_data: Optional[dict[str, Any]]

    # Exa Products (path 4)
    exa_product_data: Optional[dict[str, Any]]

    # Shared results
    affiliate_links: list[dict[str, Any]]
    has_affiliates: bool
    reviews: list[dict[str, Any]]
    exa_reviews_data: Optional[list[dict[str, Any]]]

    # Output
    source: str
    final_response: str


def initial_state(query: str, intent: str = "product_info") -> ProductState:
    return ProductState(
        query=query,
        intent=intent,
        is_energy_product=None,
        ollie_found=False,
        ollie_data=None,
        eprel_found=False,
        eprel_data=None,
        gfk_found=False,
        gfk_data=None,
        exa_product_data=None,
        affiliate_links=[],
        has_affiliates=False,
        reviews=[],
        exa_reviews_data=None,
        source="",
        final_response="",
    )
