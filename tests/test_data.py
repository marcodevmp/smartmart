"""Testes básicos de consistência dos dados sintéticos."""

from smartmart.data.sample_baskets import get_basket_count, get_baskets
from smartmart.data.sample_history import get_basket_metadata, get_baskets_for_user
from smartmart.data.sample_recipes import get_recipe_by_id, get_recipes
from smartmart.data.sample_products import (
    get_categories,
    get_product_by_id,
    get_product_ids,
    get_products,
)


def test_products_have_unique_ids():
    products = get_products()
    ids = [product["id"] for product in products]
    assert len(ids) == len(set(ids))


def test_products_have_required_fields():
    for product in get_products():
        assert product["id"]
        assert product["name"]
        assert product["category_id"]
        assert product["description"]


def test_referenced_categories_exist():
    category_ids = {category["id"] for category in get_categories()}
    for product in get_products():
        assert product["category_id"] in category_ids


def test_baskets_use_valid_products():
    valid_ids = get_product_ids()
    for basket in get_baskets():
        assert len(basket) > 0
        for product_id in basket:
            assert product_id in valid_ids


def test_get_product_by_id_finds_product():
    product = get_product_by_id("p_arroz")
    assert product is not None
    assert product["name"] == "Arroz branco 5kg"


def test_get_product_by_id_returns_none_for_unknown():
    assert get_product_by_id("p_nao_existe") is None


def test_minimum_dataset_size():
    # Garante um conjunto pequeno, mas suficiente para os exemplos.
    assert len(get_products()) >= 15
    assert len(get_categories()) >= 4
    assert get_basket_count() >= 15


def test_products_have_product_attributes():
    for product in get_products():
        assert product["price"] >= 0
        assert product["stock"] >= 0
        assert isinstance(product["on_sale"], bool)
        assert 0 <= product["discount_pct"] <= 100
        assert product["package_size"] > 0
        assert product["unit"]


def test_out_of_stock_product_exists_for_substitution_demo():
    assert get_product_by_id("p_queijo_minas")["stock"] == 0


def test_recipes_use_valid_products():
    valid_ids = get_product_ids()
    for recipe in get_recipes():
        assert recipe["name"]
        assert recipe["product_ids"]
        for product_id in recipe["product_ids"]:
            assert product_id in valid_ids
    assert get_recipe_by_id("r_churrasco")["name"] == "Churrasco da família"


def test_history_aligns_with_baskets():
    metadata = get_basket_metadata()
    assert len(metadata) == get_basket_count()
    assert len(get_baskets_for_user("u_demo")) == get_basket_count()
    assert all(item["date"] and item["occasion"] for item in metadata)
