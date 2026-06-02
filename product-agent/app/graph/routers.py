"""Pure Python routing functions — no LLM."""

from app.graph.state import ProductState


def after_ollie(state: ProductState) -> str:
    """After Ollie: respond if found, else classify energy."""
    return "respond" if state["ollie_found"] else "classify"


def after_gfk(state: ProductState) -> str:
    """After GFK: respond if found, else go to Exa products."""
    return "respond" if state["gfk_found"] else "caminho_4"


def after_exa_affiliates(state: ProductState) -> str:
    """After Exa products: respond if affiliates found, else fallback reviews."""
    return "respond" if state["has_affiliates"] else "caminho_5"


def after_classify_energy(state: ProductState) -> str:
    """Route to EPREL for energy products, GFK otherwise."""
    return "caminho_2" if state.get("is_energy_product") else "caminho_3"
