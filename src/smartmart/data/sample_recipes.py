RECIPES = [
    {
        "id": "r_churrasco",
        "name": "Churrasco da família",
        "description": "Carnes, acompanhamentos e bebidas para um churrasco em casa",
        "product_ids": ["p_carne", "p_linguica", "p_carvao", "p_pao_alho", "p_refrigerante"],
    },
    {
        "id": "r_almoco",
        "name": "Almoço de domingo",
        "description": "Refeição completa com arroz, feijão, carne e sobremesa leve",
        "product_ids": ["p_arroz", "p_feijao", "p_carne", "p_suco", "p_iogurte"],
    },
    {
        "id": "r_cafe",
        "name": "Café da manhã reforçado",
        "description": "Café, pão, laticínios e suco para começar o dia",
        "product_ids": ["p_cafe", "p_leite", "p_pao", "p_manteiga", "p_suco"],
    },
    {
        "id": "r_limpeza",
        "name": "Faxina da semana",
        "description": "Produtos para limpar a cozinha e a casa",
        "product_ids": ["p_detergente", "p_esponja", "p_sabao_po", "p_agua_sanitaria"],
    },
    {
        "id": "r_salada_fresca",
        "name": "Salada fresca do dia",
        "description": "Salada leve com hortifrúti e temperos simples para acompanhar refeições",
        "product_ids": [
            "p_tomate_cereja",
            "p_cebola_roxa",
            "p_pimentao_verde",
            "p_alface",
            "p_azeite",
            "p_vinagre",
            "p_limao",
        ],
    },
    {
        "id": "r_churrasco_completo",
        "name": "Churrasco completo",
        "description": "Churrasco caprichado com picanha, acompanhamentos, temperos e bebidas geladas",
        "product_ids": [
            "p_picanha",
            "p_carvao_3kg",
            "p_sal_grosso",
            "p_farofa",
            "p_queijo_coalho",
            "p_pao_alho",
            "p_cerveja_lata",
            "p_refrigerante",
            "p_linguica",
        ],
    },
]


def get_recipes():
    """Retorna uma cópia da lista de receitas sintéticas."""
    return [recipe.copy() for recipe in RECIPES]


def get_recipe_by_id(recipe_id):
    """Busca uma receita pelo ID. Retorna None se não encontrar."""
    for recipe in RECIPES:
        if recipe["id"] == recipe_id:
            return recipe.copy()
    return None
