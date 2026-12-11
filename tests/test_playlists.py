"""Testes das playlists derivadas do histórico sintético."""

from smartmart.analysis.playlists import (
    apply_playlist,
    build_playlists,
    fallback_playlist_name,
)
from smartmart.state import user_store


def test_build_playlists_returns_names_items_and_evidence():
    playlists = build_playlists()

    assert len(playlists) == 5
    for playlist in playlists:
        assert playlist["name"]
        assert playlist["items"]
        assert playlist["basket_count"] > 0
        assert playlist["evidence"]
        assert set(playlist["frequencies"]) == set(playlist["items"])


def test_build_playlists_is_deterministic():
    assert [item["name"] for item in build_playlists()] == [
        item["name"] for item in build_playlists()
    ]


def test_names_follow_product_examples():
    names = {playlist["name"] for playlist in build_playlists()}
    # Com o dataset expandido (120 cestas), os clusters mudam, mas os nomes
    # continuam sendo amigáveis e determinísticos (sem número de cluster).
    assert len(names) == 5
    assert all(name and "cluster" not in name.lower() for name in names)
    # Deve haver nomes reconhecíveis entre os padrões presentes.
    possible_names = {
        "Churrasco da família",
        "Café da manhã",
        "Limpeza da casa",
        "Almoço de domingo",
        "Compra semanal",
    }
    assert names & possible_names


def test_fallback_uses_content_not_cluster_number():
    facts = {
        "item_ids": ["p_carne", "p_carvao", "p_pao_alho"],
        "item_names": ["Carne", "Carvão", "Pão de alho"],
    }
    assert fallback_playlist_name(facts) == "Churrasco da família"


def test_apply_playlist_builds_cart():
    playlist = build_playlists()[1]
    cart = apply_playlist(playlist, state={"playlist_weights": {}})

    assert cart
    assert all(item in playlist["items"] for item in cart)


def test_edit_refines_weights_and_order(monkeypatch, tmp_path):
    monkeypatch.setenv("SMARTMART_USER_STATE_FILE", str(tmp_path / "user_state.json"))

    playlist = build_playlists()[0]
    original = apply_playlist(playlist)
    removed_item = original[0]
    kept_items = [item for item in original if item != removed_item]

    state = user_store.record_playlist_edit(playlist["id"], original, kept_items)
    assert state["playlist_weights"][playlist["id"]][removed_item] < 1.0
    assert state["edits"]
    assert removed_item not in apply_playlist(playlist, state=state)[:1]
