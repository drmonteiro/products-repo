"""Tests for graph routing functions."""

from app.graph.routers import after_classify_energy, after_exa_affiliates, after_gfk, after_ollie
from app.graph.state import initial_state


def test_after_ollie_respond_when_found():
    state = initial_state("test")
    state["ollie_found"] = True
    assert after_ollie(state) == "respond"


def test_after_ollie_classify_when_not_found():
    state = initial_state("test")
    state["ollie_found"] = False
    assert after_ollie(state) == "classify"


def test_after_gfk_respond_when_found():
    state = initial_state("test")
    state["gfk_found"] = True
    assert after_gfk(state) == "respond"


def test_after_gfk_exa_when_not_found():
    state = initial_state("test")
    state["gfk_found"] = False
    assert after_gfk(state) == "caminho_4"


def test_after_exa_affiliates_respond_when_has_affiliates():
    state = initial_state("test")
    state["has_affiliates"] = True
    assert after_exa_affiliates(state) == "respond"


def test_after_exa_affiliates_reviews_fallback():
    state = initial_state("test")
    state["has_affiliates"] = False
    assert after_exa_affiliates(state) == "caminho_5"


def test_after_classify_energy_routes_eprel():
    state = initial_state("frigorífico Samsung")
    state["is_energy_product"] = True
    assert after_classify_energy(state) == "caminho_2"


def test_after_classify_energy_routes_gfk():
    state = initial_state("iPhone 15")
    state["is_energy_product"] = False
    assert after_classify_energy(state) == "caminho_3"
