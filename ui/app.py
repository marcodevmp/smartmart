import os

import httpx
import pandas as pd
import streamlit as st

from smartmart.visualization.graph_view import build_pyvis_network

API_URL = os.environ.get("SMARTMART_API_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(page_title="SmartMart", page_icon="🛒")
st.title("SmartMart")
st.session_state.setdefault("cart", ["p_arroz"])


def api_get(path, params=None):
    """Faz um GET e mostra erro legível se a API falhar."""
    try:
        response = httpx.get(f"{API_URL}{path}", params=params, timeout=20.0)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as error:
        st.error(f"Não foi possível consultar {path}: {error}")
        return None


def api_post(path, body=None):
    """Faz um POST e mostra erro legível se a API falhar."""
    try:
        response = httpx.post(f"{API_URL}{path}", json=body, timeout=20.0)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as error:
        st.error(f"Não foi possível enviar {path}: {error}")
        return None


def get_product_name(product_id, product_names):
    """Retorna o nome legível de um produto ou o próprio ID."""
    return product_names.get(product_id, product_id)


@st.cache_data(show_spinner=False)
def graph_html():
    """Gera o HTML do grafo Pyvis uma vez por sessão."""
    return build_pyvis_network(height="500px").generate_html()


@st.cache_data(ttl=300)
def load_history():
    """Busca o histórico uma vez a cada 5 minutos."""
    return api_get("/history") or {}


@st.cache_data(ttl=300)
def load_playlists(occasion):
    """Busca as playlists de uma ocasião uma vez a cada 5 minutos."""
    params = {} if not occasion or occasion == "Todas" else {"occasion": occasion}
    return api_get("/playlists", params=params) or []


def render_sidebar():
    """Mostra apenas o aviso sintético e o status do LLM."""
    st.sidebar.warning(
        "Produtos, preços, estoques, cestas e históricos são fictícios e "
        "servem apenas para demonstração.",
        title="Dados sintéticos",
    )
    status = api_get("/llm/status") or {}
    if status.get("mode") == "llm":
        st.sidebar.success(f"LLM ativo: {status.get('model')}", title="Status do LLM")
    else:
        st.sidebar.info(
            f"Modo fallback: {status.get('model')} sem chave configurada.",
            title="Status do LLM",
        )


def render_cart_tab(product_names, product_ids):
    """Mostra o carrinho, as sugestões ranqueadas e o grafo interativo."""
    st.subheader("Carrinho inteligente e grafo")
    st.caption(
        "Cada sugestão vem de regras de cestas ou de relações do grafo. "
        "A ordem prioriza relevância do sinal, oferta, estoque e perfil."
    )

    selected_product = st.selectbox(
        "Produto para adicionar",
        options=product_ids,
        format_func=lambda product_id: get_product_name(product_id, product_names),
        key="selected_product",
    )
    if st.button("Adicionar ao carrinho"):
        if selected_product and selected_product not in st.session_state.cart:
            st.session_state.cart.append(selected_product)
            st.rerun()

    st.markdown("**Itens no carrinho**")
    if not st.session_state.cart:
        st.info("Adicione um produto para ver sugestões.")
    for product_id in list(st.session_state.cart):
        name_column, button_column = st.columns([5, 1])
        name_column.write(f"- {get_product_name(product_id, product_names)}")
        if button_column.button("Remover", key=f"remover_{product_id}"):
            st.session_state.cart.remove(product_id)
            st.rerun()

    if st.session_state.cart:
        suggestions = api_post(
            "/cart/suggestions",
            {"product_ids": st.session_state.cart, "top_n": 6},
        )
        if suggestions:
            table = pd.DataFrame(
                [
                    {
                        "Produto": item["name"],
                        "Preço (R$)": item["price"],
                        "Estoque": item["stock"],
                        "Oferta": "Sim" if item["on_sale"] else "Não",
                        "Fontes": ", ".join(item["sources"]),
                        "Relevância": item["signal_tier"],
                        "Preferência": item["preference_score"],
                        "Motivo": " ".join(item["reasons"]),
                    }
                    for item in suggestions
                ]
            )
            st.dataframe(
                table,
                alt="Sugestões ranqueadas com preço, estoque, oferta e motivo",
                hide_index=True,
            )

    with st.expander("Grafo interativo"):
        st.iframe(
            graph_html(),
            height=600,
            alt="Grafo com produtos, categorias, receitas e relações nomeadas",
        )


def render_playlists_tab(product_names):
    """Mostra histórico, clusters, playlists e feedback do usuário."""
    st.subheader("Playlists e simulação de histórico")
    st.caption(
        "As playlists são geradas a partir das cestas. Escolha uma ocasião para "
        "simular um histórico menor e ver novos padrões."
    )

    history_data = load_history()
    baskets = history_data.get("baskets", [])
    clusters = history_data.get("clusters", {})
    occasions = history_data.get("occasions", [])

    if baskets:
        rows = [
            {
                "Cesta": item["basket_index"],
                "Ocasião": item["occasion"],
                "Data": item["date"],
                "Cluster": item["cluster"],
                "Itens": ", ".join(get_product_name(p, product_names) for p in item["products"]),
            }
            for item in baskets
        ]
        st.dataframe(
            pd.DataFrame(rows),
            alt="Cestas históricas com ocasião, data, cluster e produtos",
            hide_index=True,
        )

    if clusters:
        summary_table = pd.DataFrame(
            [
                {
                    "Cluster": cluster_id,
                    "Cestas": cluster_info["basket_count"],
                    "Itens frequentes": ", ".join(
                        get_product_name(p, product_names) for p in cluster_info["top_products"]
                    ),
                }
                for cluster_id, cluster_info in clusters.items()
            ]
        )
        st.dataframe(
            summary_table,
            alt="Resumo dos clusters com a quantidade de cestas e itens frequentes",
            hide_index=True,
        )

    selected_occasion = st.selectbox("Ocasião para simular o histórico", options=["Todas"] + occasions)
    playlists = load_playlists(selected_occasion)

    for playlist in playlists:
        with st.expander(f"{playlist['name']} ({playlist['basket_count']} cestas parecidas)"):
            st.write(playlist.get("description", ""))
            frequency_table = pd.DataFrame(
                [
                    {
                        "Produto": get_product_name(product_id, product_names),
                        "Frequência": value,
                    }
                    for product_id, value in playlist["frequencies"].items()
                ]
            )
            st.dataframe(
                frequency_table,
                alt="Itens frequentes da playlist e suas frequências",
                hide_index=True,
            )
            if st.button("Aplicar em 1 toque", key=f"aplicar_{playlist['id']}"):
                result = api_post(f"/playlists/{playlist['id']}/apply")
                if result:
                    st.session_state.applied_playlist = result
                    st.session_state.applied_playlist_info = playlist
                    st.rerun()

    if "applied_playlist" in st.session_state:
        applied_playlist = st.session_state.applied_playlist
        playlist_info = st.session_state.applied_playlist_info
        st.success(f"Playlist '{playlist_info['name']}' aplicada ao carrinho.", title="Aplicada")

        items = applied_playlist["cart"]["items"]
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Produto": item["name"],
                        "Situação": item["status"],
                        "Detalhe": item["explanation"],
                    }
                    for item in items
                ]
            ),
            alt="Carrinho aplicado com a situação de cada item",
            hide_index=True,
        )

        original_items = applied_playlist["items_from_playlist"]
        edited_items = st.multiselect(
            "Edite o carrinho aplicado",
            options=original_items,
            default=original_items,
            format_func=lambda product_id: get_product_name(product_id, product_names),
            key="playlist_edit",
        )
        if st.button("Salvar edição (aprendizado)"):
            response_data = api_post(
                "/cart/feedback",
                {
                    "playlist_id": playlist_info["id"],
                    "original_items": original_items,
                    "edited_items": edited_items,
                },
            )
            if response_data:
                st.success("Preferência aprendida e salva no estado local.")


def render_resilience_tab(product_names, product_ids):
    """Mostra as três etapas da substituição de itens sem estoque."""
    st.subheader("Resiliência de estoque")
    st.caption(
        "Quando um item está sem estoque: (1) procuramos uma aresta "
        "SUBSTITUTES no grafo, (2) usamos similaridade semântica com filtros "
        "de negócio e (3) explicamos a troca com LLM ou fallback."
    )

    default_items = [item for item in ["p_queijo_minas", "p_arroz"] if item in product_ids]
    selected_items = st.multiselect(
        "Itens do carrinho ou da playlist",
        options=product_ids,
        default=default_items,
        format_func=lambda product_id: get_product_name(product_id, product_names),
        key="resilience_items",
    )
    if st.button("Montar carrinho resiliente"):
        result = api_post("/cart/apply", {"product_ids": selected_items})
        if result:
            st.session_state.resilient_cart = result

    if "resilient_cart" not in st.session_state:
        return

    result = st.session_state.resilient_cart
    items = result["items"]
    substitutions = result["substitutions"]
    items_column, substitutions_column, unavailable_column = st.columns(3)
    items_column.metric("Itens no carrinho", len(items))
    substitutions_column.metric("Trocas", len(substitutions))
    unavailable_column.metric(
        "Indisponíveis",
        sum(1 for item in items if item["status"] == "unavailable"),
    )

    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Item original": item["original_product_id"],
                    "Item final": item["product_id"],
                    "Situação": item["status"],
                }
                for item in items
            ]
        ),
        alt="Carrinho final com o item original, o item final e a situação",
        hide_index=True,
    )

    graph_substitutions = [item for item in substitutions if item["method"] == "graph"]
    embedding_substitutions = [item for item in substitutions if item["method"] == "embedding"]

    with st.expander("Etapa 1 — substituição por aresta no grafo"):
        if graph_substitutions:
            for item in graph_substitutions:
                st.write(f"{item['original_name']} → {item['replacement_name']}")
        else:
            st.info("Nenhuma substituição por grafo foi necessária.")

    with st.expander("Etapa 2 — similaridade semântica com filtros"):
        if embedding_substitutions:
            for item in embedding_substitutions:
                st.write(
                    f"{item['original_name']} → {item['replacement_name']} "
                    f"(similaridade {item['similarity']:.2f})"
                )
        else:
            st.info("Nenhuma substituição por embeddings foi necessária.")

    with st.expander("Etapa 3 — explicação da troca"):
        if substitutions:
            for item in substitutions:
                st.write(f"- {item['explanation']}")
        else:
            st.info("Não houve trocas para explicar.")


render_sidebar()

cart_tab, playlists_tab, resilience_tab = st.tabs(
    ["Carrinho e grafo", "Playlists e histórico", "Resiliência de estoque"],
    key="tabs",
    on_change="rerun",
)

product_names = {product["id"]: product["name"] for product in (api_get("/products") or [])}
product_ids = list(product_names)

if cart_tab.open:
    with cart_tab:
        render_cart_tab(product_names, product_ids)
if playlists_tab.open:
    with playlists_tab:
        render_playlists_tab(product_names)
if resilience_tab.open:
    with resilience_tab:
        render_resilience_tab(product_names, product_ids)
