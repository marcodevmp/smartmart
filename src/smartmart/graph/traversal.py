from collections import deque


def bfs_recommendations(
    graph,
    start_product_id,
    max_depth=2,
    cart_product_ids=None,
    allowed_relations=None,
):
    """Explora o grafo a partir de um produto usando BFS.

    Args:
        graph: grafo NetworkX com os produtos e categorias.
        start_product_id: ID do produto de origem (já no carrinho).
        max_depth: profundidade máxima da busca (quantidade de arestas).
        cart_product_ids: lista de IDs que já estão no carrinho e devem ser
            excluídos dos resultados.
        allowed_relations: lista de tipos de relação permitidos. Se None,
            todas as relações são consideradas.

    Returns:
        Lista de dicionários com:
        - node_id: ID do nó encontrado
        - name: nome do nó (quando disponível)
        - entity_type: tipo do nó (product/category)
        - relation: relação da aresta que levou até o nó
        - weight: peso da aresta, quando houver (usado como força do sinal)
        - depth: distância em arestas a partir da origem
        - path: caminho de IDs desde a origem até o nó

    Raises:
        ValueError: se o produto de origem não existir no grafo.
    """
    if start_product_id not in graph:
        raise ValueError(
            f"Produto de origem '{start_product_id}' não foi encontrado no grafo."
        )

    if max_depth < 0:
        raise ValueError("max_depth não pode ser negativo.")

    if cart_product_ids is None:
        cart_items = set()
    else:
        cart_items = set(cart_product_ids)

    # Fila guarda tuplas (node_id, depth, path).
    queue = deque()
    queue.append((start_product_id, 0, [start_product_id]))

    # Conjunto de nós já visitados para evitar ciclos e repetições.
    visited = {start_product_id}

    results = []

    while queue:
        current_node, current_depth, current_path = queue.popleft()

        # Se já atingiu a profundidade máxima, não expande mais vizinhos.
        if current_depth >= max_depth:
            continue

        # Percorre vizinhos do nó atual.
        for neighbor in graph.neighbors(current_node):
            if neighbor in visited:
                continue

            edge_data = graph.get_edge_data(current_node, neighbor) or {}
            relation = edge_data.get("relation")

            # Se foi informada uma lista de relações permitidas, filtra.
            if allowed_relations is not None and relation not in allowed_relations:
                continue

            # Marca como visitado antes de enfileirar para não repetir.
            visited.add(neighbor)
            next_depth = current_depth + 1
            next_path = current_path + [neighbor]

            node_data = graph.nodes[neighbor]
            result_item = {
                "node_id": neighbor,
                "product_id": neighbor,  # alias para compatibilidade nos testes
                "name": node_data.get("name"),
                "entity_type": node_data.get("entity_type"),
                "relation": relation,
                "weight": edge_data.get("weight"),
                "depth": next_depth,
                "path": next_path,
            }

            # Não recomenda itens que já estão no carrinho, mas ainda assim
            # permite explorar a partir deles (já foram marcados como visitados).
            if neighbor not in cart_items:
                results.append(result_item)

            queue.append((neighbor, next_depth, next_path))

    return results
