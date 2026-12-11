from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from smartmart.analysis.clustering import cluster_baskets, get_baskets_with_clusters
from smartmart.analysis.playlists import (
    apply_playlist,
    build_playlist_facts,
    build_playlists,
)
from smartmart.config import get_settings
from smartmart.data.sample_baskets import get_baskets
from smartmart.data.sample_history import get_basket_metadata
from smartmart.data.sample_products import get_categories, get_products
from smartmart.data.sample_recipes import get_recipes
from smartmart.graph.builder import build_product_graph, get_graph_summary
from smartmart.graph.traversal import bfs_recommendations
from smartmart.recommendations.engine import recommend_products
from smartmart.recommendations.substitution import apply_cart_with_resilience
from smartmart.llm.explainer import describe_playlist
from smartmart.state import user_store

app = FastAPI(
    title="SmartMart API"
)


class CartRequest(BaseModel):
    """Carrinho atual e parâmetros opcionais dos algoritmos."""

    product_ids: list[str]
    top_n: int = Field(default=5, ge=1, le=20)
    max_depth: int = Field(default=2, ge=0, le=4)
    min_support: float = Field(default=0.2, ge=0, le=1)
    min_confidence: float = Field(default=0.5, ge=0, le=1)


class FeedbackRequest(BaseModel):
    """Edição feita pelo usuário em uma playlist aplicada."""

    playlist_id: str
    original_items: list[str]
    edited_items: list[str]


def _baskets_for_occasion(occasion):
    """Seleciona as cestas de uma ocasião para simular um histórico menor."""
    baskets = get_baskets()
    if not occasion:
        return baskets

    metadata = get_basket_metadata()
    selected_baskets = [
        baskets[item["basket_index"]]
        for item in metadata
        if item["occasion"] == occasion
    ]
    if len(selected_baskets) < 5:
        raise HTTPException(
            status_code=400,
            detail=f"A ocasião '{occasion}' tem menos de 5 cestas; são necessárias 5 para o clustering.",
        )
    return selected_baskets


def _description_fallback(facts):
    """Descrição determinística quando o LLM não está ativo."""
    items = ", ".join(facts["item_names"][:3])
    return f"Padrão com {facts['basket_count']} cestas parecidas, com itens como {items}."


@app.get("/health")
def health():
    """Verifica se a API está no ar."""
    return {"status": "ok"}


@app.get("/llm/status")
def llm_status():
    """Informa se o LLM está ativo ou se a UI está no modo fallback."""
    settings = get_settings()
    active = bool(settings.smartmart_llm_api_key.strip())
    return {
        "mode": "llm" if active else "fallback",
        "model": settings.smartmart_llm_model,
    }


@app.get("/products")
def list_products():
    """Lista os produtos sintéticos do catálogo base."""
    return get_products()


@app.get("/categories")
def list_categories():
    """Lista as categorias sintéticas do catálogo base."""
    return get_categories()


@app.get("/recipes")
def list_recipes():
    """Lista receitas/ocasiões disponíveis como destino de relações."""
    return get_recipes()


@app.get("/relations")
def list_relations():
    """Lista as relações reais do grafo construído a partir dos dados base."""
    graph = build_product_graph()
    return [
        {
            "source": source,
            "target": target,
            "relation": data.get("relation"),
            "weight": data.get("weight"),
        }
        for source, target, data in graph.edges(data=True)
    ]


@app.get("/graph/summary")
def graph_summary():
    """Retorna contagens do grafo para inspeção."""
    return get_graph_summary(build_product_graph())


@app.get("/history")
def history():
    """Lista cestas sintéticas com ocasião, data, produtos e cluster."""
    baskets = get_baskets_with_clusters(n_clusters=5, random_state=42)
    metadata = get_basket_metadata()

    items = []
    for basket, metadata_item in zip(baskets, metadata):
        items.append(
            {
                "basket_index": basket["basket_index"],
                "products": basket["products"],
                "cluster": basket["cluster"],
                "date": metadata_item["date"],
                "occasion": metadata_item["occasion"],
            }
        )

    cluster_summary = cluster_baskets(n_clusters=5, random_state=42)
    return {
        "baskets": items,
        "occasions": sorted({item["occasion"] for item in items}),
        "clusters": cluster_summary["cluster_summary"],
    }


@app.get("/graph/neighbors/{product_id}")
def graph_neighbors(
    product_id: str,
    max_depth: int = Query(default=2, ge=0, le=4),
):
    """Explora a vizinhança de um produto com BFS de profundidade limitada."""
    graph = build_product_graph()
    if product_id not in graph:
        raise HTTPException(status_code=404, detail=f"Produto '{product_id}' não encontrado.")
    return bfs_recommendations(
        graph,
        start_product_id=product_id,
        max_depth=max_depth,
        allowed_relations=["COMPLEMENTS", "SUITABLE_FOR", "SUBSTITUTES"],
    )


@app.post("/cart/suggestions")
def cart_suggestions(request: CartRequest):
    """Sugestões priorizadas para o carrinho, com motivos e prioridades."""
    profile = user_store.get_user_profile()
    return recommend_products(
        cart_product_ids=request.product_ids,
        top_n=request.top_n,
        max_depth=request.max_depth,
        min_support=request.min_support,
        min_confidence=request.min_confidence,
        profile=profile,
    )


@app.post("/cart/apply")
def cart_apply(request: CartRequest):
    """Aplica um carrinho com resiliência: troca itens sem estoque quando possível."""
    return apply_cart_with_resilience(request.product_ids)


@app.get("/playlists")
def list_playlists(occasion: str | None = None):
    """Lista playlists; ``occasion`` permite simular um histórico menor."""
    baskets = _baskets_for_occasion(occasion)
    playlists = build_playlists(baskets=baskets)
    facts_list = build_playlist_facts(baskets=baskets)

    for playlist, facts in zip(playlists, facts_list):
        playlist["description"] = describe_playlist(facts, _description_fallback(facts))
    return playlists


@app.post("/playlists/{playlist_id}/apply")
def apply_playlist_to_cart(playlist_id: str):
    """Aplica uma playlist em 1 toque, já com substituições necessárias."""
    playlists = {playlist["id"]: playlist for playlist in build_playlists()}
    if playlist_id not in playlists:
        raise HTTPException(status_code=404, detail=f"Playlist '{playlist_id}' não encontrada.")

    playlist = playlists[playlist_id]
    state = user_store.load_user_state()
    items = apply_playlist(playlist, state=state)
    return {
        "playlist_id": playlist_id,
        "playlist_name": playlist["name"],
        "items_from_playlist": items,
        "cart": apply_cart_with_resilience(items),
    }


@app.post("/cart/feedback")
def cart_feedback(feedback: FeedbackRequest):
    """Registra a edição do usuário e refina os pesos da playlist."""
    playlists = {playlist["id"] for playlist in build_playlists()}
    if feedback.playlist_id not in playlists:
        raise HTTPException(
            status_code=404, detail=f"Playlist '{feedback.playlist_id}' não encontrada."
        )

    state = user_store.record_playlist_edit(
        feedback.playlist_id, feedback.original_items, feedback.edited_items
    )
    return {
        "playlist_id": feedback.playlist_id,
        "weights": state["playlist_weights"][feedback.playlist_id],
    }
