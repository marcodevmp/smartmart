import json
import os
from pathlib import Path

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from smartmart.data.sample_products import get_products as get_base_products

DEFAULT_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CACHE_FILE = REPO_ROOT / "data" / "embedding_cache.json"


def _cache_path():
    """Retorna o caminho do cache (honra variável de ambiente nos testes)."""
    return Path(os.environ.get("SMARTMART_EMBEDDING_CACHE_FILE", DEFAULT_CACHE_FILE))


def build_product_text(product):
    """Monta o texto usado para gerar o embedding de um produto."""
    name = product.get("name", "")
    description = product.get("description", "")
    category = product.get("category_id", "")
    return f"{name}. {description}. Categoria: {category}."


def load_embedding_model(model_name=DEFAULT_MODEL_NAME):
    """Carrega o modelo de embeddings.

    Importa sentence-transformers apenas quando necessário para evitar
    custo de importação/download nas etapas que não usam embeddings.
    """
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as error:
        raise ImportError(
            "sentence-transformers não está instalado. "
            "Instale com: uv add sentence-transformers"
        ) from error

    # device='cpu' mantém o protótipo simples e compatível.
    return SentenceTransformer(model_name, device="cpu")


def load_embedding_cache():
    """Lê o cache de vetores. Devolve estrutura vazia se não existir."""
    path = _cache_path()
    if not path.exists():
        return {"model_name": None, "vectors": {}}
    with path.open(encoding="utf-8") as file:
        cache = json.load(file)
    return {
        "model_name": cache.get("model_name"),
        "vectors": cache.get("vectors", {}),
    }


def save_embedding_cache(cache):
    """Salva o cache de vetores em JSON local."""
    path = _cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(cache, file, ensure_ascii=False)


def encode_products(products=None, model_name=DEFAULT_MODEL_NAME, model=None):
    """Gera embeddings para todos os produtos (sem usar cache).

    Args:
        products: lista de produtos; se None, usa o catálogo sintético.
        model_name: nome do modelo (usado se model não for fornecido).
        model: modelo já carregado (opcional, útil para reuso/cache).

    Returns:
        Dicionário com products, texts, embeddings e model_name.
    """
    if products is None:
        products = get_base_products()

    if model is None:
        model = load_embedding_model(model_name=model_name)

    texts = [build_product_text(product) for product in products]
    embeddings = np.asarray(model.encode(texts))

    return {
        "products": products,
        "texts": texts,
        "embeddings": embeddings,
        "model_name": model_name,
    }


def get_product_embeddings(
    products=None,
    model_name=DEFAULT_MODEL_NAME,
    model=None,
    use_cache=True,
):
    """Retorna embeddings do catálogo, reaproveitando o cache quando possível.

    Produtos ainda sem vetor são codificados apenas na primeira vez e
    adicionados ao cache. Se ``model`` for informado, nenhum download
    acontece — é assim que os testes usam vetores fake.
    """
    if products is None:
        products = get_base_products()

    cache = load_embedding_cache() if use_cache else {"model_name": None, "vectors": {}}
    if cache["model_name"] != model_name:
        cache = {"model_name": model_name, "vectors": {}}

    missing = [product for product in products if product["id"] not in cache["vectors"]]
    if missing:
        if model is None:
            print(
                f"Gerando embeddings com '{model_name}' (primeira execução pode baixar o modelo)."
            )
            model = load_embedding_model(model_name)
        new_embeddings = np.asarray(model.encode([build_product_text(p) for p in missing]))
        for product, vector in zip(missing, new_embeddings):
            cache["vectors"][product["id"]] = [float(value) for value in vector]
        if use_cache:
            save_embedding_cache(cache)

    embeddings = np.asarray([cache["vectors"][product["id"]] for product in products])
    return {
        "products": products,
        "embeddings": embeddings,
        "model_name": model_name,
    }


def rank_similar_products(product_id, products=None, embeddings=None, top_n=5, same_category_only=False):
    """Ranqueia produtos por similaridade semântica em relação a um produto.

    Args:
        product_id: ID do produto de referência.
        products: lista de produtos.
        embeddings: matriz de embeddings alinhada com `products`.
        top_n: quantidade máxima de resultados.
        same_category_only: se True, compara apenas com produtos da mesma categoria.

    Returns:
        Lista de dicionários com product_id, name, score e category_id.
    """
    if products is None or embeddings is None:
        raise ValueError("É necessário informar products e embeddings.")

    product_index = None
    for index, product in enumerate(products):
        if product["id"] == product_id:
            product_index = index
            break

    if product_index is None:
        raise ValueError(f"Produto '{product_id}' não foi encontrado na lista informada.")

    reference_embedding = [embeddings[product_index]]
    scores = cosine_similarity(reference_embedding, embeddings)[0]

    reference_category = products[product_index]["category_id"]
    ranked = []
    for index, score in enumerate(scores):
        candidate = products[index]
        if candidate["id"] == product_id:
            continue
        if same_category_only and candidate["category_id"] != reference_category:
            continue
        ranked.append(
            {
                "product_id": candidate["id"],
                "name": candidate["name"],
                "category_id": candidate["category_id"],
                "similarity": float(score),
            }
        )

    ranked.sort(key=lambda item: item["similarity"], reverse=True)
    return ranked[:top_n]


if __name__ == "__main__":
    # Prepara o cache uma vez para a demonstração.
    result = get_product_embeddings()
    print(
        f"Cache pronto: {len(result['products'])} produtos, "
        f"modelo '{result['model_name']}', arquivo {_cache_path()}."
    )
