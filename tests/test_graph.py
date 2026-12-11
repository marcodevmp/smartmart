"""Testes do Knowledge Graph e da travessia BFS."""

import networkx as nx

from smartmart.graph.builder import build_product_graph, get_graph_summary
from smartmart.graph.traversal import bfs_recommendations


def test_graph_contains_products_and_categories():
    graph = build_product_graph()
    summary = get_graph_summary(graph)

    # Os valores originais devem estar presentes; o dataset foi expandido.
    assert summary["product_nodes"] >= 56
    assert summary["category_nodes"] >= 8
    assert summary["recipe_nodes"] >= 6
    assert summary["total_nodes"] == (
        summary["product_nodes"] + summary["category_nodes"] + summary["recipe_nodes"]
    )


def test_product_belongs_to_correct_category():
    graph = build_product_graph()

    assert graph.nodes["p_arroz"]["category_id"] == "cat_graos"
    assert graph.has_edge("p_arroz", "cat_graos")
    assert graph.edges["p_arroz", "cat_graos"]["relation"] == "BELONGS_TO"


def test_complements_relation_exists():
    graph = build_product_graph()

    assert graph.has_edge("p_arroz", "p_feijao")
    assert graph.edges["p_arroz", "p_feijao"]["relation"] == "COMPLEMENTS"


def test_substitutes_relation_exists_with_documented_weight():
    graph = build_product_graph()

    edge = graph.edges["p_leite", "p_leite_desnatado"]
    assert edge["relation"] == "SUBSTITUTES"
    assert 0 <= edge["weight"] <= 1


def test_suitable_for_relation_links_product_to_recipe():
    graph = build_product_graph()

    assert graph.nodes["r_churrasco"]["entity_type"] == "recipe"
    assert graph.has_edge("p_carne", "r_churrasco")
    assert graph.edges["p_carne", "r_churrasco"]["relation"] == "SUITABLE_FOR"


def test_bfs_does_not_return_start_node():
    graph = build_product_graph()
    results = bfs_recommendations(graph, "p_arroz", max_depth=2)

    result_ids = [item["product_id"] for item in results]
    assert "p_arroz" not in result_ids


def test_bfs_respects_max_depth():
    graph = build_product_graph()
    depth_1 = bfs_recommendations(graph, "p_arroz", max_depth=1)
    depth_2 = bfs_recommendations(graph, "p_arroz", max_depth=2)

    ids_depth_1 = {item["product_id"] for item in depth_1}
    ids_depth_2 = {item["product_id"] for item in depth_2}

    # Com profundidade 1, feijão é vizinho direto. Açúcar pode aparecer em
    # profundidade 2 via feijão/café dependendo do caminho, mas não em 1.
    assert "p_feijao" in ids_depth_1
    assert ids_depth_1.issubset(ids_depth_2)
    assert all(item["depth"] <= 1 for item in depth_1)
    assert all(item["depth"] <= 2 for item in depth_2)


def test_bfs_does_not_loop_on_cycle():
    graph = nx.Graph()
    graph.add_node("p1", entity_type="product", name="Produto 1")
    graph.add_node("p2", entity_type="product", name="Produto 2")
    graph.add_node("p3", entity_type="product", name="Produto 3")
    graph.add_edge("p1", "p2", relation="COMPLEMENTS")
    graph.add_edge("p2", "p3", relation="COMPLEMENTS")
    graph.add_edge("p3", "p1", relation="COMPLEMENTS")  # ciclo

    results = bfs_recommendations(graph, "p1", max_depth=5)
    result_ids = [item["product_id"] for item in results]

    # Deve visitar cada nó no máximo uma vez e terminar.
    assert result_ids.count("p2") == 1
    assert result_ids.count("p3") == 1


def test_bfs_excludes_cart_items():
    graph = build_product_graph()
    results = bfs_recommendations(
        graph,
        "p_arroz",
        max_depth=2,
        cart_product_ids=["p_feijao"],
    )

    result_ids = [item["product_id"] for item in results]
    assert "p_feijao" not in result_ids


def test_bfs_filters_by_relation_type():
    graph = build_product_graph()
    results = bfs_recommendations(
        graph,
        "p_arroz",
        max_depth=1,
        allowed_relations=["BELONGS_TO"],
    )

    # Com apenas BELONGS_TO a partir do produto, o único vizinho direto é a categoria.
    assert len(results) == 1
    assert results[0]["product_id"] == "cat_graos"
    assert results[0]["relation"] == "BELONGS_TO"


def test_bfs_raises_for_unknown_product():
    graph = build_product_graph()
    try:
        bfs_recommendations(graph, "p_inexistente", max_depth=2)
        assert False, "Deveria ter levantado ValueError"
    except ValueError as error:
        assert "não foi encontrado" in str(error)
