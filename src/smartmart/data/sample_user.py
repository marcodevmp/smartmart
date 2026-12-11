USER_PROFILE = {
    "id": "u_demo",
    "name": "Marina",
    "preferred_categories": [
        "cat_graos",
        "cat_carnes",
        "cat_cafe",
        "cat_hortifruti",
        "cat_temperos",
    ],
    "favorite_products": [
        "p_arroz",
        "p_feijao",
        "p_cafe",
        "p_carne",
        "p_picanha",
        "p_tomate_cereja",
        "p_azeite",
    ],
    "frequent_recipes": [
        "r_churrasco",
        "r_almoco",
        "r_churrasco_completo",
        "r_salada_fresca",
    ],
}


def get_user_profile():
    """Retorna uma cópia do perfil sintético padrão."""
    return {
        "id": USER_PROFILE["id"],
        "name": USER_PROFILE["name"],
        "preferred_categories": list(USER_PROFILE["preferred_categories"]),
        "favorite_products": list(USER_PROFILE["favorite_products"]),
        "frequent_recipes": list(USER_PROFILE["frequent_recipes"]),
    }
