"""Testes da análise de cestas (Market Basket Analysis)."""

import pandas as pd

from smartmart.analysis.market_basket import (
    build_basket_dataframe,
    find_frequent_itemsets,
    generate_association_rules,
    recommend_from_rules,
)


def test_build_basket_dataframe_one_hot_format():
    baskets = [["p_arroz", "p_feijao"], ["p_arroz", "p_cafe"]]
    df = build_basket_dataframe(baskets)

    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["p_arroz", "p_cafe", "p_feijao"] or set(df.columns) == {
        "p_arroz",
        "p_cafe",
        "p_feijao",
    }
    assert len(df) == 2
    # Valores devem ser booleanos/0-1 (one-hot)
    assert df["p_arroz"].dtype == bool
    assert bool(df.loc[0, "p_arroz"]) is True
    assert bool(df.loc[0, "p_cafe"]) is False


def test_apriori_finds_known_frequent_pair():
    # Dataset pequeno e determinístico: arroz e feijão aparecem juntos em 3/4 cestas.
    baskets = [
        ["p_arroz", "p_feijao", "p_oleo"],
        ["p_arroz", "p_feijao"],
        ["p_arroz", "p_feijao", "p_cafe"],
        ["p_cafe", "p_leite"],
    ]
    itemsets = find_frequent_itemsets(baskets=baskets, min_support=0.5)

    # Converte itemsets (frozenset) para conjunto de tuplas para facilitar verificação.
    found = {tuple(sorted(items)) for items in itemsets["itemsets"]}
    assert ("p_arroz", "p_feijao") in found


def test_rules_contain_expected_metrics():
    baskets = [
        ["p_arroz", "p_feijao", "p_oleo"],
        ["p_arroz", "p_feijao"],
        ["p_arroz", "p_feijao", "p_cafe"],
        ["p_cafe", "p_leite"],
    ]
    rules = generate_association_rules(baskets=baskets, min_support=0.5, min_confidence=0.5)

    assert not rules.empty
    for column in ["antecedents", "consequents", "support", "confidence", "lift"]:
        assert column in rules.columns

    # Métricas devem estar em faixas válidas.
    assert (rules["support"] >= 0).all() and (rules["support"] <= 1).all()
    assert (rules["confidence"] >= 0).all() and (rules["confidence"] <= 1).all()
    assert (rules["lift"] >= 0).all()


def test_rule_recommendations_exclude_cart():
    baskets = [
        ["p_arroz", "p_feijao", "p_oleo"],
        ["p_arroz", "p_feijao"],
        ["p_arroz", "p_feijao", "p_cafe"],
        ["p_cafe", "p_leite"],
    ]
    rules = generate_association_rules(baskets=baskets, min_support=0.5, min_confidence=0.5)
    recs = recommend_from_rules(rules, cart_product_ids=["p_arroz"], top_n=5)

    recommended_ids = [rec["product_id"] for rec in recs]
    assert "p_arroz" not in recommended_ids
    # Com esses dados, feijão deve ser recomendado para quem tem arroz.
    assert "p_feijao" in recommended_ids
    # Cada recomendação deve trazer justificativa.
    assert all("explanation" in rec for rec in recs)
