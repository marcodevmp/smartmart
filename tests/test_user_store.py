"""Testes do estado local do usuário sintético."""

from smartmart.state import user_store


def test_initial_state_comes_from_synthetic_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("SMARTMART_USER_STATE_FILE", str(tmp_path / "user.json"))

    profile = user_store.get_user_profile()
    assert profile["id"] == "u_demo"
    assert "p_arroz" in profile["favorite_products"]
    assert "r_churrasco" in profile["frequent_recipes"]


def test_edit_is_persisted_and_recalculates_weights(monkeypatch, tmp_path):
    path = tmp_path / "user.json"
    monkeypatch.setenv("SMARTMART_USER_STATE_FILE", str(path))

    state = user_store.record_playlist_edit(
        "playlist_1", ["p_arroz", "p_feijao"], ["p_arroz", "p_suco"]
    )
    weights = state["playlist_weights"]["playlist_1"]

    assert weights["p_arroz"] > 0.5
    assert weights["p_feijao"] < 0.5
    assert weights["p_suco"] > 0.5
    assert path.exists()

    saved = user_store.load_user_state()
    assert saved["playlist_weights"]["playlist_1"] == weights
    assert saved["edits"][0]["added"] == ["p_suco"]
