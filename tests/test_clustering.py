"""Testes da clusterização de cestas."""

import pytest

from smartmart.analysis.clustering import (
    build_basket_matrix,
    cluster_baskets,
    get_baskets_with_clusters,
)
from smartmart.data.sample_baskets import get_baskets


def test_build_basket_matrix_has_one_row_per_basket():
    baskets = get_baskets()
    matrix = build_basket_matrix(baskets)

    assert len(matrix) == len(baskets)
    # Todas as colunas são produtos presentes nas cestas.
    assert "p_arroz" in matrix.columns
    # Valores são 0 ou 1.
    assert set(matrix["p_arroz"].unique()).issubset({0, 1})


def test_clustering_returns_one_label_per_basket():
    baskets = get_baskets()
    result = cluster_baskets(baskets=baskets, n_clusters=3, random_state=42)

    assert len(result["labels"]) == len(baskets)
    assert set(result["labels"]).issubset({0, 1, 2})


def test_clustering_is_reproducible_with_same_seed():
    baskets = get_baskets()
    result_a = cluster_baskets(baskets=baskets, n_clusters=3, random_state=42)
    result_b = cluster_baskets(baskets=baskets, n_clusters=3, random_state=42)

    assert result_a["labels"] == result_b["labels"]


def test_clustering_fails_with_insufficient_baskets():
    baskets = [["p_arroz", "p_feijao"], ["p_cafe", "p_leite"]]
    with pytest.raises(ValueError):
        cluster_baskets(baskets=baskets, n_clusters=3, random_state=42)


def test_get_baskets_with_clusters_format():
    labeled = get_baskets_with_clusters(n_clusters=3, random_state=42)
    assert len(labeled) == len(get_baskets())
    assert "basket_index" in labeled[0]
    assert "products" in labeled[0]
    assert "cluster" in labeled[0]
