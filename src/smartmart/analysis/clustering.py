import pandas as pd
from sklearn.cluster import KMeans

from smartmart.data.sample_baskets import get_baskets


def build_basket_matrix(baskets=None):
    """Cria uma matriz (DataFrame) cesta x produto com valores 0/1.

    Args:
        baskets: lista de cestas; se None, usa as cestas sintéticas.

    Returns:
        DataFrame em que cada linha é uma cesta e cada coluna um produto.
        O valor é 1 se o produto está na cesta, 0 caso contrário.
    """
    if baskets is None:
        baskets = get_baskets()

    # Coleta todos os produtos que aparecem em alguma cesta.
    all_products = sorted({product_id for basket in baskets for product_id in basket})

    rows = []
    for basket in baskets:
        basket_set = set(basket)
        row = {product_id: 1 for product_id in all_products if product_id in basket_set}
        # Garante 0 para produtos ausentes.
        for product_id in all_products:
            if product_id not in row:
                row[product_id] = 0
        rows.append(row)

    matrix = pd.DataFrame(rows, columns=all_products)
    return matrix


def cluster_baskets(baskets=None, n_clusters=5, random_state=42):
    """Agrupa cestas semelhantes usando KMeans.

    Args:
        baskets: lista de cestas; se None, usa as cestas sintéticas.
        n_clusters: número de grupos (k). Deve ser >= 2 e <= número de cestas.
        random_state: semente para tornar o resultado reproduzível.

    Returns:
        Dicionário com:
        - labels: lista com o cluster de cada cesta (na mesma ordem das cestas)
        - n_clusters: número de clusters usado
        - cluster_summary: resumo dos produtos mais comuns por cluster

    Raises:
        ValueError: se não houver cestas suficientes para o número de clusters.
    """
    if baskets is None:
        baskets = get_baskets()

    if len(baskets) < n_clusters:
        raise ValueError(
            f"Não é possível criar {n_clusters} clusters com apenas {len(baskets)} cestas."
        )
    if n_clusters < 2:
        raise ValueError("n_clusters deve ser pelo menos 2.")

    matrix = build_basket_matrix(baskets)

    model = KMeans(n_clusters=n_clusters, random_state=random_state, n_init=10)
    labels = model.fit_predict(matrix)

    # Monta um resumo simples: produtos mais frequentes em cada cluster.
    matrix_with_cluster = matrix.copy()
    matrix_with_cluster["cluster"] = labels

    cluster_summary = {}
    for cluster_id in sorted(matrix_with_cluster["cluster"].unique()):
        cluster_rows = matrix_with_cluster[matrix_with_cluster["cluster"] == cluster_id]
        product_columns = [col for col in cluster_rows.columns if col != "cluster"]
        # Média de presença (0 a 1) por produto dentro do cluster.
        means = cluster_rows[product_columns].mean().sort_values(ascending=False)
        top_products = [product_id for product_id, value in means.items() if value > 0]
        cluster_summary[int(cluster_id)] = {
            "basket_count": int(len(cluster_rows)),
            "top_products": top_products[:5],
        }

    return {
        "labels": [int(label) for label in labels],
        "n_clusters": n_clusters,
        "cluster_summary": cluster_summary,
    }


def get_baskets_with_clusters(baskets=None, n_clusters=5, random_state=42):
    """Retorna as cestas com o cluster atribuído a cada uma."""
    if baskets is None:
        baskets = get_baskets()

    result = cluster_baskets(baskets=baskets, n_clusters=n_clusters, random_state=random_state)
    labeled_baskets = []
    for index, basket in enumerate(baskets):
        labeled_baskets.append(
            {
                "basket_index": index,
                "products": basket.copy(),
                "cluster": result["labels"][index],
            }
        )
    return labeled_baskets
