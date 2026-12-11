from smartmart.analysis.market_basket import (
    generate_association_rules,
    recommend_from_rules,
)
from smartmart.data.sample_baskets import get_baskets
from smartmart.data.sample_products import get_products
from smartmart.data.sample_recipes import get_recipe_by_id
from smartmart.graph.builder import build_product_graph
from smartmart.graph.traversal import bfs_recommendations
from smartmart.recommendations.ranking import rank_candidates
from smartmart.state import user_store


def _index_products():
    """Monta o dicionário ID -> produto do catálogo base."""
    return {product["id"]: product for product in get_products()}


def _reason_from_rule(recommendation, products_by_id):
    """Escreve o motivo de uma regra usando nomes, não só IDs."""
    antecedents = [
        products_by_id[item]["name"] if item in products_by_id else item
        for item in recommendation["based_on"]
    ]
    consequent = products_by_id.get(recommendation["product_id"])
    consequent_name = consequent["name"] if consequent else recommendation["product_id"]
    return (
        f"Quem compra {', '.join(antecedents)} também compra '{consequent_name}' "
        f"(suporte={recommendation['support']:.2f}, "
        f"confiança={recommendation['confidence']:.2f}, "
        f"lift={recommendation['lift']:.2f})."
    )


def _reason_from_graph(item, source_name, frequent_recipe_names):
    """Escreve o motivo de uma aresta do grafo em linguagem natural."""
    relation = item.get("relation")

    if relation == "COMPLEMENTS":
        return f"Combina com {source_name}."

    if relation == "SUITABLE_FOR":
        # O nó da receita é o penúltimo do caminho: produto -> receita -> produto.
        path = item.get("path", [])
        recipe_id = path[-2] if len(path) >= 2 else item["node_id"]
        recipe = get_recipe_by_id(recipe_id)
        if recipe is None:
            return "Relacionado a uma receita do catálogo."
        recipe_name = recipe["name"]
        if recipe_name in frequent_recipe_names:
            return f"Ingrediente de '{recipe_name}' que você costuma fazer."
        return f"Ingrediente da receita '{recipe_name}'."

    return (
        f"Conectado no grafo pela relação {relation} "
        f"(distância {item.get('depth')} passo(s))."
    )


def recommend_products(
    cart_product_ids,
    top_n=5,
    max_depth=2,
    min_support=0.2,
    min_confidence=0.5,
    profile=None,
):
    """Gera recomendações priorizadas para o carrinho atual.

    Args:
        cart_product_ids: lista de IDs de produtos no carrinho.
        top_n: número máximo de recomendações.
        max_depth: profundidade máxima da BFS.
        min_support: suporte mínimo das regras.
        min_confidence: confiança mínima das regras.
        profile: preferências do usuário; se None, carrega o perfil salvo.

    Returns:
        Lista de dicionários com product_id, name, reasons, sources,
        signal_strength e os campos de priorização (signal_tier, offer_score,
        stock_score, preference_score).
    """
    if not cart_product_ids:
        return []

    cart_items = list(dict.fromkeys(cart_product_ids))  # remove duplicados preservando ordem
    cart_set = set(cart_items)
    products_by_id = _index_products()
    if profile is None:
        profile = user_store.get_user_profile()

    # Nomes das receitas que o usuário costuma fazer (para o motivo natural).
    frequent_recipe_names = set()
    for recipe_id in profile.get("frequent_recipes", []):
        recipe = get_recipe_by_id(recipe_id)
        if recipe:
            frequent_recipe_names.add(recipe["name"])

    # Dicionário temporário: agrupa sinais do mesmo produto antes de ordenar.
    candidates_by_id = {}

    def add_candidate(product_id, reason, source, strength):
        """Acumula justificativas e mantém a maior força de sinal."""
        if product_id in cart_set or product_id not in products_by_id:
            return
        candidate = candidates_by_id.setdefault(
            product_id,
            {
                "product_id": product_id,
                "reasons": [],
                "sources": set(),
                "signal_strength": 0.0,
            },
        )
        if reason not in candidate["reasons"]:
            candidate["reasons"].append(reason)
        candidate["sources"].add(source)
        candidate["signal_strength"] = max(candidate["signal_strength"], float(strength))

    # Sinal: regras de associação (Market Basket Analysis).
    rules = generate_association_rules(
        baskets=get_baskets(),
        min_support=min_support,
        min_confidence=min_confidence,
    )
    for recommendation in recommend_from_rules(
        rules, cart_product_ids=cart_items, top_n=top_n * 3
    ):
        add_candidate(
            recommendation["product_id"],
            _reason_from_rule(recommendation, products_by_id),
            "market_basket",
            recommendation["confidence"],
        )

    # Sinal: Knowledge Graph + BFS (complementos e receitas).
    graph = build_product_graph()
    for cart_product_id in cart_items:
        if cart_product_id not in graph:
            continue
        source_product = products_by_id.get(cart_product_id)
        source_name = source_product["name"] if source_product else cart_product_id

        graph_results = bfs_recommendations(
            graph,
            start_product_id=cart_product_id,
            max_depth=max_depth,
            cart_product_ids=cart_items,
            allowed_relations=["COMPLEMENTS", "SUITABLE_FOR"],
        )
        for item in graph_results:
            if item.get("entity_type") != "product":
                continue
            strength = item.get("weight")
            if strength is None:
                strength = 0.8 if item.get("relation") == "SUITABLE_FOR" else 0.5
            add_candidate(
                item["product_id"],
                _reason_from_graph(item, source_name, frequent_recipe_names),
                "knowledge_graph",
                strength,
            )

    # Ordenação explicável e conversão para lista.
    ranked = rank_candidates(list(candidates_by_id.values()), products_by_id, profile)
    recommendations = []
    for item in ranked[:top_n]:
        recommendations.append(
            {
                "product_id": item["product_id"],
                "name": item["name"],
                "reasons": item["reasons"],
                "sources": sorted(item["sources"]),
                "signal_strength": round(item["signal_strength"], 3),
                "signal_tier": item["signal_tier"],
                "offer_score": item["offer_score"],
                "stock_score": item["stock_score"],
                "preference_score": item["preference_score"],
                "price": item["price"],
                "stock": item["stock"],
                "on_sale": item["on_sale"],
                "discount_pct": item["discount_pct"],
            }
        )
    return recommendations
