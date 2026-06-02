"""LangGraph definition for the product agent."""

from langgraph.graph import END, StateGraph

from app.graph.routers import (
    after_classify_energy,
    after_exa_affiliates,
    after_gfk,
    after_ollie,
)
from app.graph.state import ProductState
from app.nodes.energy_classifier import classify_energy
from app.nodes.eprel import caminho_2_eprel
from app.nodes.exa_products import caminho_4_exa_products
from app.nodes.exa_reviews import caminho_5_exa_reviews
from app.nodes.gfk import caminho_3_gfk
from app.nodes.ollie import caminho_1_ollie
from app.nodes.response_generator import generate_response


def build_graph():
    graph = StateGraph(ProductState)

    graph.add_node("caminho_1_ollie", caminho_1_ollie)
    graph.add_node("classify_energy", classify_energy)
    graph.add_node("caminho_2_eprel", caminho_2_eprel)
    graph.add_node("caminho_3_gfk", caminho_3_gfk)
    graph.add_node("caminho_4_exa_products", caminho_4_exa_products)
    graph.add_node("caminho_5_exa_reviews", caminho_5_exa_reviews)
    graph.add_node("respond", generate_response)

    graph.set_entry_point("caminho_1_ollie")

    graph.add_conditional_edges(
        "caminho_1_ollie",
        after_ollie,
        {"respond": "respond", "classify": "classify_energy"},
    )

    graph.add_conditional_edges(
        "classify_energy",
        after_classify_energy,
        {"caminho_2": "caminho_2_eprel", "caminho_3": "caminho_3_gfk"},
    )

    graph.add_edge("caminho_2_eprel", "respond")

    graph.add_conditional_edges(
        "caminho_3_gfk",
        after_gfk,
        {"respond": "respond", "caminho_4": "caminho_4_exa_products"},
    )

    graph.add_conditional_edges(
        "caminho_4_exa_products",
        after_exa_affiliates,
        {"respond": "respond", "caminho_5": "caminho_5_exa_reviews"},
    )

    graph.add_edge("caminho_5_exa_reviews", "respond")
    graph.add_edge("respond", END)

    return graph.compile()


_compiled_graph = None


def get_graph():
    """Return singleton compiled graph (Layer 2)."""
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph
