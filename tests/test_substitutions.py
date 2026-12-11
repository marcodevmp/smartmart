"""Testes da resiliência de compra (substituições)."""

import numpy as np

from smartmart.recommendations.substitution import (
    apply_cart_with_resilience,
    find_graph_substitute,
    find_semantic_substitute,
    resolve_substitution,
)


def test_graph_substitute_has_stock():
    assert find_graph_substitute("p_queijo_minas") == "p_queijo"


def test_graph_resolution_explains_swap():
    result = resolve_substitution("p_queijo_minas")

    assert result["status"] == "substituted"
    assert result["method"] == "graph"
    assert result["replacement_id"] == "p_queijo"
    assert "estoque" in result["explanation"]


def test_available_item_is_not_replaced():
    result = resolve_substitution("p_arroz")

    assert result["status"] == "available"
    assert result["replacement_id"] is None


def test_resilient_cart_keeps_all_items():
    result = apply_cart_with_resilience(["p_queijo_minas", "p_arroz"])

    assert len(result["items"]) == 2
    assert len(result["substitutions"]) == 1
    assert all(item["status"] in {"available", "substituted", "unavailable"} for item in result["items"])


def test_semantic_substitution_respects_business_filters():
    products = [
        {
            "id": "p_target",
            "name": "Produto sem estoque",
            "category_id": "cat_laticinios",
            "description": "Iogurte natural para teste de substituição",
            "stock": 0,
            "package_size": 170,
            "unit": "g",
        },
        {
            "id": "p_candidate",
            "name": "Substituto adequado",
            "category_id": "cat_laticinios",
            "description": "Iogurte natural em pote similar",
            "stock": 5,
            "package_size": 170,
            "unit": "g",
        },
        {
            "id": "p_other",
            "name": "Produto de outra categoria",
            "category_id": "cat_limpeza",
            "description": "Detergente",
            "stock": 5,
            "package_size": 1,
            "unit": "kg",
        },
    ]
    products_by_id = {product["id"]: product for product in products}
    # Vetores fake: o candidato é parecido; o produto de limpeza é distante.
    embeddings = np.array([[1.0, 0.0], [0.95, 0.05], [0.0, 1.0]])

    substitute_id, similarity = find_semantic_substitute(
        "p_target",
        products=products,
        embeddings=embeddings,
        products_by_id=products_by_id,
    )

    assert substitute_id == "p_candidate"
    assert similarity > 0.6


def test_no_solution_item_remains_unavailable_and_explained():
    product = {
        "id": "p_isolado",
        "name": "Produto isolado sem estoque",
        "category_id": "cat_isolada",
        "description": "Produto sem substituto conhecido",
        "stock": 0,
        "package_size": 1,
        "unit": "un",
    }

    result = resolve_substitution(
        "p_isolado",
        products_by_id={"p_isolado": product},
        embeddings=np.array([[1.0, 0.0]]),
    )

    assert result["status"] == "unavailable"
    assert result["original_id"] == "p_isolado"
    assert "indisponível" in result["explanation"]
