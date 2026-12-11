import networkx as nx

from smartmart.data.sample_products import get_categories, get_products
from smartmart.data.sample_recipes import get_recipes

# Relações complementares base, com peso demonstrativo entre 0 e 1.
# O peso é apenas uma forma simples de ordenar sugestões, não é probabilidade.
COMPLEMENT_RELATIONS = [
    ("p_arroz", "p_feijao", 0.9),
    ("p_arroz", "p_oleo", 0.6),
    ("p_feijao", "p_oleo", 0.5),
    ("p_cafe", "p_leite", 0.9),
    ("p_cafe", "p_acucar", 0.7),
    ("p_pao", "p_manteiga", 0.8),
    ("p_pao", "p_queijo", 0.7),
    ("p_pao", "p_leite", 0.6),
    ("p_carne", "p_carvao", 0.9),
    ("p_carne", "p_linguica", 0.7),
    ("p_carne", "p_pao_alho", 0.6),
    ("p_carvao", "p_linguica", 0.7),
    ("p_carne", "p_refrigerante", 0.5),
    ("p_detergente", "p_esponja", 0.9),
    ("p_sabao_po", "p_agua_sanitaria", 0.6),
    ("p_picanha", "p_carvao_3kg", 0.95),
    ("p_picanha", "p_cerveja_lata", 0.7),
    ("p_picanha", "p_sal_grosso", 0.9),
    ("p_picanha", "p_farofa", 0.75),
    ("p_picanha", "p_queijo_coalho", 0.7),
    ("p_picanha", "p_linguica", 0.8),
    ("p_carvao_3kg", "p_sal_grosso", 0.6),
    ("p_carvao_3kg", "p_linguica", 0.7),
    ("p_cerveja_lata", "p_pao_alho", 0.5),
    ("p_queijo_coalho", "p_carvao_3kg", 0.6),
    ("p_frango", "p_carvao_3kg", 0.7),
    ("p_coracao_frango", "p_carvao_3kg", 0.7),
    ("p_tomate_cereja", "p_cebola_roxa", 0.85),
    ("p_tomate_cereja", "p_pimentao_verde", 0.8),
    ("p_tomate_cereja", "p_alface", 0.85),
    ("p_tomate_cereja", "p_azeite", 0.7),
    ("p_alface", "p_azeite", 0.7),
    ("p_alface", "p_vinagre", 0.6),
    ("p_azeite", "p_vinagre", 0.7),
    ("p_cebola_roxa", "p_limao", 0.5),
    ("p_pao_frances", "p_manteiga", 0.85),
    ("p_pao_frances", "p_cafe", 0.8),
    ("p_pao_frances", "p_leite", 0.7),
    ("p_pao_frances", "p_queijo", 0.7),
    ("p_mel", "p_pao_frances", 0.6),
    ("p_aveia", "p_leite", 0.8),
    ("p_aveia", "p_mel", 0.6),
    ("p_macarrao", "p_molho_tomate", 0.9),
    ("p_macarrao", "p_alho", 0.6),
    ("p_arroz", "p_alho", 0.4),
    ("p_feijao", "p_alho", 0.5),
    ("p_feijao_preto", "p_arroz", 0.8),
    ("p_desinfetante", "p_agua_sanitaria", 0.7),
    ("p_desinfetante", "p_detergente", 0.6),
    ("p_saco_lixo", "p_detergente", 0.4),
    ("p_saco_lixo", "p_sabao_po", 0.4),
]

SUBSTITUTE_RELATIONS = [
    ("p_leite", "p_leite_desnatado", 0.9),
    ("p_refrigerante", "p_refrigerante_guarana", 0.85),
    ("p_acucar", "p_acucar_mascavo", 0.7),
    ("p_queijo", "p_queijo_minas", 0.6),
    ("p_sal_grosso", "p_sal_marinho", 0.85),
    ("p_cerveja_lata", "p_cerveja_pilsen", 0.9),
]


def build_product_graph():
    """Cria o grafo com produtos, categorias, receitas e relações.

    Retorna:
        nx.Graph: grafo não direcionado. A direção semântica de cada relação
        fica no atributo ``relation``; isso mantém a BFS simples e simétrica.
    """
    graph = nx.Graph()

    # Nós de categoria (dados base sintéticos).
    for category in get_categories():
        graph.add_node(
            category["id"],
            name=category["name"],
            entity_type="category",
        )

    # Nós de produto + relação BELONGS_TO.
    for product in get_products():
        graph.add_node(
            product["id"],
            name=product["name"],
            entity_type="product",
            category_id=product["category_id"],
            description=product["description"],
            price=product["price"],
            stock=product["stock"],
            on_sale=product["on_sale"],
        )
        graph.add_edge(
            product["id"],
            product["category_id"],
            relation="BELONGS_TO",
        )

    # Nós de receita + arestas SUITABLE_FOR para cada ingrediente.
    for recipe in get_recipes():
        graph.add_node(
            recipe["id"],
            name=recipe["name"],
            entity_type="recipe",
            description=recipe["description"],
        )
        for product_id in recipe["product_ids"]:
            if product_id in graph:
                graph.add_edge(product_id, recipe["id"], relation="SUITABLE_FOR")

    # Relações complementares entre produtos.
    for product_a, product_b, weight in COMPLEMENT_RELATIONS:
        if product_a in graph and product_b in graph:
            graph.add_edge(
                product_a,
                product_b,
                relation="COMPLEMENTS",
                weight=weight,
            )

    # Substituições funcionais curadas.
    for product_a, product_b, weight in SUBSTITUTE_RELATIONS:
        if product_a in graph and product_b in graph:
            graph.add_edge(
                product_a,
                product_b,
                relation="SUBSTITUTES",
                weight=weight,
            )

    return graph


def get_graph_summary(graph):
    """Retorna um resumo simples do grafo para inspeção manual."""
    counts = {"product": 0, "category": 0, "recipe": 0}
    for _, data in graph.nodes(data=True):
        entity_type = data.get("entity_type")
        if entity_type in counts:
            counts[entity_type] += 1

    relation_counts = {}
    for _, _, data in graph.edges(data=True):
        relation = data.get("relation", "UNKNOWN")
        relation_counts[relation] = relation_counts.get(relation, 0) + 1

    return {
        "total_nodes": graph.number_of_nodes(),
        "total_edges": graph.number_of_edges(),
        "product_nodes": counts["product"],
        "category_nodes": counts["category"],
        "recipe_nodes": counts["recipe"],
        "relations": relation_counts,
    }
