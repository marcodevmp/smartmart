"""Testes HTTP dos endpoints do SmartMart."""

import pytest
from fastapi.testclient import TestClient

from smartmart.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_state(monkeypatch, tmp_path):
    """Isola o estado do usuário para não sujar a demo real."""
    monkeypatch.setenv("SMARTMART_USER_STATE_FILE", str(tmp_path / "user.json"))


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_basic_list_endpoints():
    products = client.get("/products").json()
    categories = client.get("/categories").json()
    recipes = client.get("/recipes").json()
    summary = client.get("/graph/summary").json()

    # Verifica os itens originais preservados (compatibilidade) e a expansão.
    product_ids = {product["id"] for product in products}
    category_ids = {category["id"] for category in categories}
    recipe_ids = {recipe["id"] for recipe in recipes}

    assert {"p_arroz", "p_feijao", "p_cafe", "p_queijo_minas"}.issubset(product_ids)
    assert len(products) >= 56
    assert {"cat_graos", "cat_hortifruti", "cat_temperos"}.issubset(category_ids)
    assert len(categories) >= 8
    assert {"r_churrasco", "r_almoco", "r_salada_fresca", "r_churrasco_completo"}.issubset(recipe_ids)
    assert summary["recipe_nodes"] == len(recipes)
    assert len(client.get("/relations").json())


def test_graph_neighbors():
    response = client.get("/graph/neighbors/p_arroz", params={"max_depth": 1})
    assert response.status_code == 200
    assert "p_feijao" in [item["product_id"] for item in response.json()]


def test_unknown_product_neighbors_returns_404():
    assert client.get("/graph/neighbors/p_inexistente").status_code == 404


def test_suggestions_and_resilience_via_api():
    response = client.post("/cart/suggestions", json={"product_ids": ["p_arroz"], "top_n": 5})
    assert response.status_code == 200
    suggestions = response.json()
    assert suggestions
    assert all(item["reasons"] for item in suggestions)
    assert all("signal_tier" in item for item in suggestions)

    resilient = client.post("/cart/apply", json={"product_ids": ["p_queijo_minas", "p_arroz"]})
    assert resilient.status_code == 200
    data = resilient.json()
    assert len(data["items"]) == 2
    assert data["substitutions"][0]["replacement_id"] == "p_queijo"


def test_playlists_and_one_touch_application():
    playlists = client.get("/playlists").json()
    assert len(playlists) == 5

    first = playlists[0]
    response = client.post(f"/playlists/{first['id']}/apply")
    assert response.status_code == 200
    data = response.json()
    assert data["playlist_name"] == first["name"]
    assert len(data["cart"]["items"]) == len(data["items_from_playlist"])


def test_unknown_playlist_returns_404():
    assert client.post("/playlists/playlist_999/apply").status_code == 404


def test_feedback_refines_weights_via_api():
    playlists = client.get("/playlists").json()
    first = playlists[0]
    original = first["items"]

    response = client.post(
        "/cart/feedback",
        json={
            "playlist_id": first["id"],
            "original_items": original,
            "edited_items": original[:-1] if len(original) > 1 else [],
        },
    )
    assert response.status_code == 200
    assert response.json()["weights"]
