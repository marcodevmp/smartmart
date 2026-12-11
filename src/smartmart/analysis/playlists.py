from smartmart.analysis.clustering import cluster_baskets
from smartmart.data.sample_baskets import get_baskets
from smartmart.data.sample_products import (
    get_categories,
    get_product_ids,
    get_products,
)
from smartmart.llm.explainer import name_playlist
from smartmart.state import user_store

MIN_ITEM_FREQUENCY = 0.5
MAX_ITEMS_PER_PLAYLIST = 8


def _product_maps():
    """Retorna mapas ID -> nome e ID -> nome da categoria."""
    products = get_products()
    product_names = {product["id"]: product["name"] for product in products}
    category_names = {
        category["id"]: category["name"] for category in get_categories()
    }
    return products, product_names, category_names


def build_playlist_facts(baskets=None, n_clusters=5, random_state=42):
    """Extrai os fatos de cada grupo de cestas antes de pedir um nome."""
    if baskets is None:
        baskets = get_baskets()

    clustering = cluster_baskets(
        baskets=baskets, n_clusters=n_clusters, random_state=random_state
    )
    labels = clustering["labels"]
    products, product_names, category_names = _product_maps()

    facts_list = []
    for cluster_id in sorted(set(labels)):
        indexes = [index for index, label in enumerate(labels) if label == cluster_id]
        basket_count = len(indexes)

        frequencies = {}
        for index in indexes:
            for product_id in baskets[index]:
                frequencies[product_id] = frequencies.get(product_id, 0) + 1

        ordered = sorted(frequencies.items(), key=lambda pair: (-pair[1], pair[0]))
        items = [
            product_id
            for product_id, count in ordered
            if count / basket_count >= MIN_ITEM_FREQUENCY
        ][:MAX_ITEMS_PER_PLAYLIST]
        if not items and ordered:
            items = [ordered[0][0]]  # garante uma playlist não vazia

        categories = sorted(
            {
                category_names.get(product["category_id"], product["category_id"])
                for product in products
                if product["id"] in items
            }
        )

        facts_list.append(
            {
                "cluster_id": cluster_id,
                "basket_count": basket_count,
                "items": items,
                "item_ids": list(items),
                "item_names": [product_names.get(item_id, item_id) for item_id in items],
                "frequencies": {
                    item_id: round(frequencies[item_id] / basket_count, 2)
                    for item_id in items
                },
                "categories": categories,
            }
        )
    return facts_list


def fallback_playlist_name(facts):
    """Nome determinístico a partir do conteúdo da playlist (sem LLM)."""
    item_ids = set(facts["item_ids"])

    if {"p_carne", "p_carvao"}.issubset(item_ids):
        return "Churrasco da família"
    if {"p_cafe", "p_leite", "p_pao"}.issubset(item_ids):
        return "Café da manhã"
    if {"p_detergente", "p_esponja"}.issubset(item_ids):
        return "Limpeza da casa"
    if {"p_arroz", "p_feijao", "p_carne"}.issubset(item_ids):
        return "Almoço de domingo"
    if {"p_arroz", "p_feijao"}.issubset(item_ids) and (
        "p_oleo" in item_ids or {"p_cafe", "p_leite"} & item_ids
    ):
        return "Compra semanal"

    names = facts["item_names"][:2]
    return "Cesta com " + " e ".join(names) if names else "Cesta personalizada"


def build_playlists(baskets=None, n_clusters=5, random_state=42):
    """Monta as playlists com nome, itens e evidências."""
    facts_list = build_playlist_facts(
        baskets=baskets, n_clusters=n_clusters, random_state=random_state
    )
    playlists = []

    for index, facts in enumerate(facts_list, start=1):
        fallback_name = fallback_playlist_name(facts)
        name = name_playlist(facts, fallback_name)
        playlists.append(
            {
                "id": f"playlist_{index}",
                "name": name,
                "items": facts["items"],
                "item_names": facts["item_names"],
                "categories": facts["categories"],
                "basket_count": facts["basket_count"],
                "frequencies": facts["frequencies"],
                "evidence": [
                    f"Grupo com {facts['basket_count']} cestas parecidas.",
                    "Itens presentes em pelo menos "
                    f"{MIN_ITEM_FREQUENCY:.0%} dessas cestas.",
                ],
            }
        )
    return playlists


def apply_playlist(playlist, state=None):
    """Monta o carrinho a partir da playlist, respeitando pesos aprendidos.

    Itens que o usuário removeu em edições anteriores têm peso menor e, por
    isso, aparecem depois. Isso é o "aprendizado contínuo" em forma simples.
    """
    if state is None:
        state = user_store.load_user_state()

    weights = state["playlist_weights"].get(playlist["id"], {})
    available_ids = get_product_ids()
    items = [item for item in playlist["items"] if item in available_ids]

    indexed_items = list(enumerate(items))
    indexed_items.sort(key=lambda pair: (-weights.get(pair[1], 1.0), pair[0]))
    return [product_id for _, product_id in indexed_items]
