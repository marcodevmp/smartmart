import json
import os
from pathlib import Path

from smartmart.data.sample_user import get_user_profile as get_default_profile

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_USER_STATE_FILE = REPO_ROOT / "data" / "user_state.json"

_PROFILE_KEYS = (
    "id",
    "name",
    "preferred_categories",
    "favorite_products",
    "frequent_recipes",
)


def _storage_path():
    """Retorna o caminho do JSON de estado do usuário."""
    return Path(os.environ.get("SMARTMART_USER_STATE_FILE", DEFAULT_USER_STATE_FILE))


def _default_state():
    """Estado inicial, derivado do perfil sintético."""
    state = get_default_profile()
    state["playlist_weights"] = {}
    state["edits"] = []
    return state


def load_user_state():
    """Carrega o estado salvo, mesclando com os valores padrão."""
    state = _default_state()
    path = _storage_path()

    if not path.exists():
        return state

    with path.open(encoding="utf-8") as file:
        saved = json.load(file)

    for key in _PROFILE_KEYS:
        if key in saved:
            state[key] = saved[key]
    if isinstance(saved.get("playlist_weights"), dict):
        state["playlist_weights"] = saved["playlist_weights"]
    if isinstance(saved.get("edits"), list):
        state["edits"] = saved["edits"]
    return state


def save_user_state(state):
    """Salva o estado do usuário em JSON local."""
    path = _storage_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)


def get_user_profile():
    """Retorna só as preferências usadas pela priorização do carrinho."""
    state = load_user_state()
    return {key: state[key] for key in _PROFILE_KEYS}


def _clamp_weight(value):
    """Mantém o peso aprendido em uma faixa pequena e explicável."""
    return round(max(0.1, min(1.0, value)), 2)


def record_playlist_edit(playlist_id, original_items, edited_items):
    """Refina os pesos de uma playlist a partir da edição feita pelo usuário.

    Regras simples e determinísticas:
    - item mantido: +0,05;
    - item removido: -0,10;
    - item adicionado: +0,10.

    Args:
        playlist_id: identificador da playlist editada.
        original_items: IDs que vieram da playlist.
        edited_items: IDs que ficaram no carrinho após a edição.

    Returns:
        O estado atualizado (já salvo).
    """
    state = load_user_state()
    weights = state["playlist_weights"].setdefault(playlist_id, {})

    original = set(original_items)
    edited = set(edited_items)

    for product_id in original & edited:
        weights[product_id] = _clamp_weight(weights.get(product_id, 0.5) + 0.05)
    for product_id in original - edited:
        weights[product_id] = _clamp_weight(weights.get(product_id, 0.5) - 0.10)
    for product_id in edited - original:
        weights[product_id] = _clamp_weight(weights.get(product_id, 0.5) + 0.10)

    state["edits"].append(
        {
            "playlist_id": playlist_id,
            "removed": sorted(original - edited),
            "added": sorted(edited - original),
        }
    )

    save_user_state(state)
    return state
