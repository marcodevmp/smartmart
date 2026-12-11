"""Testes da integração de recomendações."""

from smartmart.recommendations.engine import recommend_products


def test_recommendations_exclude_cart_items():
    cart = ["p_arroz", "p_feijao"]
    recs = recommend_products(cart_product_ids=cart, top_n=10)

    recommended_ids = [rec["product_id"] for rec in recs]
    assert "p_arroz" not in recommended_ids
    assert "p_feijao" not in recommended_ids


def test_recommendations_include_reasons():
    cart = ["p_arroz"]
    recs = recommend_products(cart_product_ids=cart, top_n=10)

    assert len(recs) > 0
    for rec in recs:
        assert rec["product_id"]
        assert rec["name"]
        assert isinstance(rec["reasons"], list)
        assert len(rec["reasons"]) > 0
        assert isinstance(rec["sources"], list)
        assert len(rec["sources"]) > 0


def test_recommendations_for_empty_cart():
    assert recommend_products(cart_product_ids=[], top_n=5) == []


def test_recommendations_expose_priority_criteria():
    recs = recommend_products(cart_product_ids=["p_arroz"], top_n=10)

    assert recs
    for rec in recs:
        assert "signal_tier" in rec
        assert "offer_score" in rec
        assert "stock_score" in rec
        assert "preference_score" in rec
        assert rec["stock"] > 0
        assert rec["stock_score"] > 0


def test_recommendations_sort_by_relevance_offer_stock_preference():
    recs = recommend_products(cart_product_ids=["p_arroz"], top_n=10)
    keys = [
        (-rec["signal_tier"], -rec["offer_score"], -rec["stock_score"], -rec["preference_score"], rec["name"])
        for rec in recs
    ]
    assert keys == sorted(keys)


def test_reasons_are_natural_and_hide_ids():
    recs = recommend_products(cart_product_ids=["p_arroz"], top_n=20)

    assert any("Ingrediente de" in reason for rec in recs for reason in rec["reasons"])
    assert all("p_" not in reason for rec in recs for reason in rec["reasons"])


def test_recommendations_skip_out_of_stock_items():
    recs = recommend_products(cart_product_ids=["p_leite"], top_n=20)
    assert "p_queijo_minas" not in [rec["product_id"] for rec in recs]
