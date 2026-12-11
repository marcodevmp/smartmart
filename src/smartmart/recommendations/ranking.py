def preference_score(product, profile):
    """Pontuação simples de preferência (0 a 3)."""
    score = 0
    if product["id"] in profile.get("favorite_products", []):
        score += 2
    if product["category_id"] in profile.get("preferred_categories", []):
        score += 1
    return score


def signal_tier(candidate):
    """Converte a força do sinal (0 a 1) em um inteiro pequeno para ordenar."""
    strength = float(candidate.get("signal_strength", 0) or 0)
    return int(round(max(0.0, min(1.0, strength)) * 10))


def rank_candidates(candidates, products_by_id, profile=None):
    """Filtra e ordena candidatos segundo a prioridade documentada.

    Args:
        candidates: lista de dicionários com ``product_id`` e ``signal_strength``.
        products_by_id: dicionário ID -> produto (catálogo combinado).
        profile: preferências do usuário (opcional).

    Returns:
        Lista ordenada, com os campos de priorização acrescentados.
    """
    if profile is None:
        profile = {}

    ranked = []
    for candidate in candidates:
        product = products_by_id.get(candidate["product_id"])
        if product is None:
            continue
        if product.get("stock", 0) <= 0:
            continue

        item = dict(candidate)
        item["name"] = product["name"]
        item["price"] = product["price"]
        item["stock"] = product["stock"]
        item["on_sale"] = product["on_sale"]
        item["discount_pct"] = product["discount_pct"]
        item["signal_tier"] = signal_tier(candidate)
        item["offer_score"] = 1 if product["on_sale"] else 0
        item["stock_score"] = product["stock"]
        item["preference_score"] = preference_score(product, profile)
        ranked.append(item)

    ranked.sort(
        key=lambda item: (
            -item["signal_tier"],
            -item["offer_score"],
            -item["stock_score"],
            -item["preference_score"],
            item["name"],
        )
    )
    return ranked
