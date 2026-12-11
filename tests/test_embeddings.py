"""Testes do módulo de embeddings.

Os testes evitam baixar modelos reais. Usamos embeddings fake para validar
o cálculo de similaridade e o tratamento de erros.
"""

import numpy as np
import pytest

from smartmart.analysis.embeddings import build_product_text, rank_similar_products


def test_build_product_text_contains_name_and_description():
    product = {
        "id": "p_arroz",
        "name": "Arroz branco 5kg",
        "category_id": "cat_graos",
        "description": "Arroz branco tipo 1 pacote de 5kg",
    }
    text = build_product_text(product)

    assert "Arroz branco 5kg" in text
    assert "tipo 1" in text
    assert "cat_graos" in text


def test_rank_similar_products_sorts_by_similarity():
    products = [
        {"id": "p1", "name": "Arroz branco", "category_id": "cat_graos", "description": "arroz"},
        {"id": "p2", "name": "Feijão carioca", "category_id": "cat_graos", "description": "feijao"},
        {"id": "p3", "name": "Detergente", "category_id": "cat_limpeza", "description": "limpeza"},
    ]
    # Embeddings fake: p1 e p2 são próximos, p3 é distante.
    embeddings = np.array(
        [
            [1.0, 0.0],
            [0.9, 0.1],
            [0.0, 1.0],
        ]
    )

    ranked = rank_similar_products("p1", products=products, embeddings=embeddings, top_n=2)

    assert [item["product_id"] for item in ranked] == ["p2", "p3"]
    assert ranked[0]["similarity"] > ranked[1]["similarity"]


def test_rank_similar_products_filters_same_category():
    products = [
        {"id": "p1", "name": "Arroz branco", "category_id": "cat_graos", "description": "arroz"},
        {"id": "p2", "name": "Feijão carioca", "category_id": "cat_graos", "description": "feijao"},
        {"id": "p3", "name": "Detergente", "category_id": "cat_limpeza", "description": "limpeza"},
    ]
    embeddings = np.array(
        [
            [1.0, 0.0],
            [0.8, 0.2],
            [0.99, 0.01],  # muito parecido no vetor, mas categoria diferente
        ]
    )

    ranked = rank_similar_products(
        "p1",
        products=products,
        embeddings=embeddings,
        top_n=5,
        same_category_only=True,
    )

    assert [item["product_id"] for item in ranked] == ["p2"]


def test_rank_similar_products_requires_existing_product():
    products = [{"id": "p1", "name": "Arroz", "category_id": "cat_graos", "description": "arroz"}]
    embeddings = np.array([[1.0, 0.0]])

    with pytest.raises(ValueError):
        rank_similar_products("p_nao_existe", products=products, embeddings=embeddings)
