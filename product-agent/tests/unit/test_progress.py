"""Tests for graph progress messages."""

from app.graph.progress import messages_for_node


def test_ollie_not_found_messages():
    msgs = messages_for_node("caminho_1_ollie", {"ollie_found": False})
    assert "Não encontrei no Ollie." in msgs
    assert "A classificar tipo de produto..." in msgs


def test_ollie_found_messages():
    msgs = messages_for_node("caminho_1_ollie", {"ollie_found": True})
    assert msgs == ["Encontrei informação no Ollie.", "A gerar resposta final..."]


def test_gfk_not_found_falls_through_to_exa():
    msgs = messages_for_node("caminho_3_gfk", {"gfk_found": False})
    assert "Não encontrei no GFK." in msgs
    assert "A pesquisar no Exa (produtos)..." in msgs


def test_exa_no_affiliates_goes_to_reviews():
    msgs = messages_for_node(
        "caminho_4_exa_products",
        {"exa_product_data": {"results": [{"title": "x"}]}, "has_affiliates": False},
    )
    assert "A pesquisar reviews no Exa..." in msgs
