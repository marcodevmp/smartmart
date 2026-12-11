from smartmart.analysis.embeddings import (
    get_product_embeddings,
    rank_similar_products,
)
from smartmart.data.sample_products import get_products
from smartmart.graph.builder import build_product_graph
from smartmart.llm.explainer import explain_substitution

MIN_SEMANTIC_SIMILARITY = 0.60


def _products_by_id():
    """Monta o mapa ID -> produto do catálogo base."""
    return {product["id"]: product for product in get_products()}


def find_graph_substitute(product_id, graph=None, products_by_id=None):
    """Retorna o melhor vizinho SUBSTITUTES com estoque, ou None."""
    if graph is None:
        graph = build_product_graph()
    if products_by_id is None:
        products_by_id = _products_by_id()
    if product_id not in graph:
        return None

    candidates = []
    for neighbor, edge_data in graph[product_id].items():
        if edge_data.get("relation") != "SUBSTITUTES":
            continue
        if graph.nodes[neighbor].get("entity_type") != "product":
            continue
        product = products_by_id.get(neighbor)
        if product is None or product["stock"] <= 0:
            continue
        candidates.append((float(edge_data.get("weight", 0)), neighbor))

    if not candidates:
        return None
    candidates.sort(key=lambda pair: (-pair[0], pair[1]))
    return candidates[0][1]


def _passes_business_filters(original, candidate):
    """Verifica categoria, unidade, tamanho e estoque do candidato."""
    return (
        candidate["id"] != original["id"]
        and candidate["category_id"] == original["category_id"]
        and candidate["unit"] == original["unit"]
        and candidate["package_size"] == original["package_size"]
        and candidate["stock"] > 0
    )


def find_semantic_substitute(
    product_id,
    products=None,
    embeddings=None,
    products_by_id=None,
    min_similarity=MIN_SEMANTIC_SIMILARITY,
):
    """Retorna (id, similaridade) do melhor substituto semântico, ou (None, None)."""
    if products is None:
        products = get_products()
    if products_by_id is None:
        products_by_id = {product["id"]: product for product in products}
    original = products_by_id.get(product_id)
    if original is None:
        return None, None

    if embeddings is None:
        # Primeira chamada sem cache pode baixar o modelo; nas chamadas
        # seguintes o cache local evita o download.
        embeddings = get_product_embeddings(products=products)["embeddings"]

    ranked = rank_similar_products(
        product_id, products=products, embeddings=embeddings, top_n=len(products)
    )
    for item in ranked:
        if item["similarity"] < min_similarity:
            break  # a lista já vem ordenada pela similaridade
        candidate = products_by_id.get(item["product_id"])
        if candidate and _passes_business_filters(original, candidate):
            return item["product_id"], item["similarity"]
    return None, None


def _fallback_explanation(original_name, replacement_name, method, similarity):
    """Explicação determinística usada quando o LLM não está configurado."""
    if method == "graph":
        return (
            f"'{original_name}' está sem estoque; trocamos por '{replacement_name}' "
            "por equivalência declarada no grafo."
        )
    if method == "embedding" and similarity is not None:
        return (
            f"'{original_name}' está sem estoque; trocamos por '{replacement_name}' "
            f"por similaridade semântica ({similarity:.2f}), com mesma categoria e embalagem."
        )
    return (
        f"'{original_name}' está sem estoque e não encontramos substituto adequado; "
        "o item permanece no carrinho como indisponível."
    )


def resolve_substitution(product_id, graph=None, products_by_id=None, embeddings=None):
    """Resolve a situação de estoque de um produto.

    Returns:
        Dicionário com original, substituto (quando houver), método,
        similaridade (quando houver) e explicação em português.
    """
    if products_by_id is None:
        products_by_id = _products_by_id()
    original = products_by_id.get(product_id)
    if original is None:
        raise ValueError(f"Produto '{product_id}' não existe no catálogo.")

    if original["stock"] > 0:
        return {
            "original_id": product_id,
            "original_name": original["name"],
            "replacement_id": None,
            "replacement_name": None,
            "status": "available",
            "method": "none",
            "similarity": None,
            "explanation": f"'{original['name']}' está disponível em estoque.",
        }

    # Substituto explícito no grafo.
    replacement_id = find_graph_substitute(
        product_id, graph=graph, products_by_id=products_by_id
    )
    method = "graph"
    similarity = None

    # Fallback semântico, quando o grafo não tem equivalência declarada.
    if replacement_id is None:
        replacement_id, similarity = find_semantic_substitute(
            product_id, products=list(products_by_id.values()), embeddings=embeddings,
            products_by_id=products_by_id,
        )
        method = "embedding" if replacement_id else "none"

    replacement = products_by_id.get(replacement_id)
    replacement_name = replacement["name"] if replacement else None
    status = "substituted" if replacement else "unavailable"
    fallback = _fallback_explanation(
        original["name"], replacement_name or original["name"], method, similarity
    )

    if replacement:
        facts = {
            "original_name": original["name"],
            "replacement_name": replacement_name,
            "method": "grafo" if method == "graph" else "similaridade semântica",
            "similarity": similarity,
        }
        explanation = explain_substitution(facts, fallback)
    else:
        explanation = fallback

    return {
        "original_id": product_id,
        "original_name": original["name"],
        "replacement_id": replacement_id,
        "replacement_name": replacement_name,
        "status": status,
        "method": method,
        "similarity": similarity,
        "explanation": explanation,
    }


def apply_cart_with_resilience(cart_product_ids, embeddings=None):
    """Monta o carrinho final, substituindo itens sem estoque quando possível.

    Returns:
        Dicionário com ``items`` (carrinho final, sempre completo) e
        ``substitutions`` (auditoria das trocas realizadas).
    """
    products_by_id = _products_by_id()
    graph = build_product_graph()
    items = []
    substitutions = []

    for product_id in dict.fromkeys(cart_product_ids):
        result = resolve_substitution(
            product_id,
            graph=graph,
            products_by_id=products_by_id,
            embeddings=embeddings,
        )
        final_id = result["replacement_id"] or result["original_id"]
        final_product = products_by_id.get(final_id)
        items.append(
            {
                "original_product_id": result["original_id"],
                "product_id": final_id,
                "name": final_product["name"] if final_product else result["original_name"],
                "status": result["status"],
                "explanation": result["explanation"],
            }
        )
        if result["status"] == "substituted":
            substitutions.append(result)

    return {"items": items, "substitutions": substitutions}
