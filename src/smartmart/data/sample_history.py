from datetime import date, timedelta

from smartmart.data.sample_baskets import get_baskets

# Faixas de índices que correspondem aos padrões das cestas sintéticas.
_PATTERN_RANGES = [
    (0, 4, "refeicao_basica"),
    (5, 9, "cafe_da_manha"),
    (10, 14, "churrasco"),
    (15, 18, "limpeza"),
    (19, 21, "mista"),
    (22, 26, "refeicao_basica"),
    (27, 31, "cafe_da_manha"),
    (32, 35, "churrasco"),
    (36, 37, "limpeza"),
    (38, 43, "semanal"),
    (44, 58, "churrasco_completo"),
    (59, 73, "hortifruti_salada"),
    (74, 88, "cafe_da_manha_reforcado"),
    (89, 104, "compra_basica_semanal"),
    (105, 119, "limpeza_pesada"),
]

_FIRST_DATE = date(2026, 8, 3)
_DAYS_BETWEEN_BASKETS = 3


def _occasion_for_index(index):
    """Descobre a ocasião de uma cesta pelo seu índice."""
    for start, end, occasion in _PATTERN_RANGES:
        if start <= index <= end:
            return occasion
    return "mista"


def get_basket_metadata():
    """Retorna metadados alinhados com ``get_baskets()`` (uma entrada por cesta)."""
    metadata = []
    for index in range(len(get_baskets())):
        basket_date = _FIRST_DATE + timedelta(days=_DAYS_BETWEEN_BASKETS * index)
        metadata.append(
            {
                "basket_index": index,
                "user_id": "u_demo",
                "date": basket_date.isoformat(),
                "occasion": _occasion_for_index(index),
            }
        )
    return metadata


def get_baskets_for_user(user_id):
    """Retorna apenas as cestas de um usuário (histórico fictício)."""
    baskets = get_baskets()
    metadata = get_basket_metadata()
    return [
        baskets[item["basket_index"]]
        for item in metadata
        if item["user_id"] == user_id
    ]
