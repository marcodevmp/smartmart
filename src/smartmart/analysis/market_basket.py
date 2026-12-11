import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder

from smartmart.data.sample_baskets import get_baskets


def build_basket_dataframe(baskets=None):
    """Converte cestas (lista de listas) em uma tabela one-hot (True/False).

    Args:
        baskets: lista de cestas; se None, usa as cestas sintéticas padrão.

    Returns:
        DataFrame pandas com uma coluna por produto e uma linha por cesta.
    """
    if baskets is None:
        baskets = get_baskets()

    encoder = TransactionEncoder()
    encoded_array = encoder.fit(baskets).transform(baskets)
    dataframe = pd.DataFrame(encoded_array, columns=encoder.columns_)
    return dataframe


def find_frequent_itemsets(baskets=None, min_support=0.2):
    """Encontra conjuntos de itens frequentes com Apriori.

    Args:
        baskets: lista de cestas; se None, usa as cestas sintéticas.
        min_support: suporte mínimo (proporção de cestas). Ex.: 0.2 = 20%.

    Returns:
        DataFrame com colunas 'support' e 'itemsets'.
    """
    basket_df = build_basket_dataframe(baskets)
    frequent_itemsets = apriori(basket_df, min_support=min_support, use_colnames=True)
    frequent_itemsets = frequent_itemsets.sort_values(by="support", ascending=False)
    return frequent_itemsets.reset_index(drop=True)


def generate_association_rules(baskets=None, min_support=0.2, min_confidence=0.5):
    """Gera regras de associação a partir das cestas.

    Args:
        baskets: lista de cestas; se None, usa as cestas sintéticas.
        min_support: suporte mínimo para o Apriori.
        min_confidence: confiança mínima para filtrar regras.

    Returns:
        DataFrame com regras (antecedents, consequents, support, confidence, lift).
        Retorna DataFrame vazio se não houver regras.
    """
    frequent_itemsets = find_frequent_itemsets(baskets=baskets, min_support=min_support)

    if frequent_itemsets.empty:
        return pd.DataFrame(
            columns=["antecedents", "consequents", "support", "confidence", "lift"]
        )

    rules = association_rules(frequent_itemsets, metric="confidence", min_threshold=min_confidence)

    if rules.empty:
        return rules

    rules = rules.sort_values(by=["lift", "confidence"], ascending=False)
    return rules.reset_index(drop=True)


def recommend_from_rules(rules_df, cart_product_ids, top_n=5):
    """Sugere produtos com base em regras de associação.

    Só considera regras cujo antecedente esteja inteiro no carrinho.
    Remove produtos que já estão no carrinho e duplicados.

    Args:
        rules_df: DataFrame de regras (saída de generate_association_rules).
        cart_product_ids: lista de IDs de produtos no carrinho.
        top_n: máximo de recomendações.

    Returns:
        Lista de dicionários com produto recomendado e métricas da regra.
    """
    cart_items = set(cart_product_ids)
    recommendations = []
    seen_products = set()

    for _, row in rules_df.iterrows():
        antecedents = set(row["antecedents"])
        consequents = set(row["consequents"])

        # A regra só se aplica se todos os itens do antecedente estão no carrinho.
        if not antecedents.issubset(cart_items):
            continue

        for product_id in consequents:
            if product_id in cart_items or product_id in seen_products:
                continue

            seen_products.add(product_id)
            recommendations.append(
                {
                    "product_id": product_id,
                    "based_on": sorted(antecedents),
                    "support": float(row["support"]),
                    "confidence": float(row["confidence"]),
                    "lift": float(row["lift"]),
                    "explanation": (
                        f"Quem compra {sorted(antecedents)} também compra "
                        f"'{product_id}' (suporte={row['support']:.2f}, "
                        f"confiança={row['confidence']:.2f}, lift={row['lift']:.2f})."
                    ),
                }
            )

            if len(recommendations) >= top_n:
                return recommendations

    return recommendations
