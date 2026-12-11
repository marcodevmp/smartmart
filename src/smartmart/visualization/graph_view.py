from pyvis.network import Network

from smartmart.graph.builder import build_product_graph


# Cores simples por tipo de entidade (apenas para facilitar a visualização).
NODE_COLORS = {
    "product": "#4C78A8",
    "category": "#F58518",
    "recipe": "#2CA02C",
}

NODE_SHAPES = {
    "product": "dot",
    "category": "box",
    "recipe": "star",
}


def build_pyvis_network(graph=None, height="700px", width="100%"):
    """Converte um grafo NetworkX em uma rede Pyvis.

    Args:
        graph: grafo NetworkX. Se None, usa o grafo padrão do SmartMart.
        height: altura do componente HTML.
        width: largura do componente HTML.

    Returns:
        Network (Pyvis) pronta para ser salva em HTML.
    """
    if graph is None:
        graph = build_product_graph()

    net = Network(height=height, width=width, notebook=False, directed=False)
    net.force_atlas_2based()

    # Adiciona nós com estilo baseado no tipo.
    for node_id, data in graph.nodes(data=True):
        entity_type = data.get("entity_type", "unknown")
        label = data.get("name", str(node_id))
        title_lines = [f"ID: {node_id}", f"Tipo: {entity_type}", f"Nome: {label}"]
        if data.get("category_id"):
            title_lines.append(f"Categoria: {data['category_id']}")
        if data.get("description"):
            title_lines.append(f"Descrição: {data['description']}")

        net.add_node(
            node_id,
            label=label,
            title="\n".join(title_lines),
            color=NODE_COLORS.get(entity_type, "#999999"),
            shape=NODE_SHAPES.get(entity_type, "dot"),
        )

    # Adiciona arestas com rótulo da relação.
    for source, target, data in graph.edges(data=True):
        relation = data.get("relation", "")
        weight = data.get("weight")
        title = f"Relação: {relation}"
        if weight is not None:
            title += f"\nPeso (demonstrativo): {weight}"

        net.add_edge(source, target, label=relation, title=title)

    return net


def save_graph_html(output_path="graph.html", graph=None):
    """Gera e salva a visualização do grafo em um arquivo HTML.

    Args:
        output_path: caminho do arquivo HTML de saída.
        graph: grafo NetworkX opcional.

    Returns:
        O caminho do arquivo gerado.
    """
    net = build_pyvis_network(graph=graph)
    net.save_graph(output_path)
    return output_path


if __name__ == "__main__":
    # Execução manual simples para demonstração.
    output = save_graph_html("smartmart_graph.html")
    print(f"Grafo salvo em: {output}")
