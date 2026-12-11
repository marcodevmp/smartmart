from openai import OpenAI, OpenAIError

from smartmart.config import get_settings

_SYSTEM_PROMPT = (
    "Você é um redator de um aplicativo de supermercado. "
    "Use apenas os fatos fornecidos. Não invente produtos, números, categorias "
    "nem relações. Responda em português do Brasil, de forma curta e natural."
)

# Textos já gerados nesta execução. Evita pagar uma nova chamada ao LLM quando
# a mesma playlist ou a mesma substituição aparece de novo.
_LLM_CACHE: dict[str, str] = {}


def _cache_key(model, cache_input):
    """Monta a chave com o modelo e o conteúdo de entrada da solicitação."""
    return f"{model}|{cache_input}"


def _ask_llm(prompt, max_chars, cache_input):
    """Chama o LLM. Retorna None quando não há chave ou ocorre OpenAIError."""
    settings = get_settings()
    if not settings.smartmart_llm_api_key.strip():
        return None

    cache_key = _cache_key(settings.smartmart_llm_model, cache_input)
    if cache_key in _LLM_CACHE:
        return _LLM_CACHE[cache_key]

    try:
        client = OpenAI(
            api_key=settings.smartmart_llm_api_key,
            base_url=settings.smartmart_llm_base_url,
            timeout=10.0,
        )
        response = client.chat.completions.create(
            model=settings.smartmart_llm_model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
        )
        text = (response.choices[0].message.content or "").strip()
    except OpenAIError:
        return None

    if not text:
        return None

    cleaned_text = " ".join(text.split())[:max_chars]
    _LLM_CACHE[cache_key] = cleaned_text
    return cleaned_text


def name_playlist(facts, fallback_name):
    """Sugere um nome amigável para uma playlist.

    Args:
        facts: dict com nomes dos itens, categorias e quantidade de cestas.
        fallback_name: nome determinístico usado quando o LLM não responde.

    Returns:
        Nome curto em português. Nunca contém IDs de produto.
    """
    item_names = facts.get("item_names", [])
    prompt = (
        "Dê um nome curto (no máximo 5 palavras) para este padrão de compra. "
        f"Itens: {', '.join(item_names)}. "
        f"Categorias: {', '.join(facts.get('categories', []))}. "
        f"Aparece em {facts.get('basket_count', 0)} cestas parecidas. "
        "Responda apenas com o nome."
    )
    cache_input = f"nome|{','.join(facts.get('item_ids', []))}|{facts.get('basket_count', 0)}"
    name = _ask_llm(prompt, max_chars=60, cache_input=cache_input)
    if name is None:
        return fallback_name

    # O nome precisa ser verificável: não pode conter IDs técnicos.
    if any(item_id in name for item_id in facts.get("item_ids", [])):
        return fallback_name
    return name


def describe_playlist(facts, fallback_text):
    """Escreve uma descrição curta de um padrão de compra.

    Args:
        facts: fatos já calculados pelo módulo de playlists.
        fallback_text: descrição determinística usada sem LLM.

    Returns:
        Descrição em português ou o texto de fallback.
    """
    prompt = (
        "Descreva em uma frase este padrão de compra. "
        f"Itens: {', '.join(facts.get('item_names', []))}. "
        f"Categorias: {', '.join(facts.get('categories', []))}. "
        f"Aparece em {facts.get('basket_count', 0)} cestas parecidas."
    )
    cache_input = f"descricao|{','.join(facts.get('item_ids', []))}|{facts.get('basket_count', 0)}"
    description = _ask_llm(prompt, max_chars=200, cache_input=cache_input)
    return fallback_text if description is None else description


def explain_substitution(facts, fallback_text):
    """Explica uma substituição usando apenas fatos calculados.

    Args:
        facts: dict com nome do produto original, nome do substituto, método
            e similaridade (quando houver).
        fallback_text: explicação determinística usada sem LLM.

    Returns:
        Texto curto em português.
    """
    criterion = (
        "equivalência funcional cadastrada no grafo de produtos"
        if facts["method"] == "graph"
        else "similaridade semântica entre as descrições dos produtos"
    )
    prompt = (
        f"Fato: o produto '{facts['original_name']}' está sem estoque e foi substituído "
        f"por '{facts['replacement_name']}' usando {criterion}. "
    )
    if facts.get("similarity") is not None:
        prompt += f"Índice de similaridade: {facts['similarity']:.2f} (de 0 a 1). "
    prompt += (
        "Com base apenas nesse fato, escreva uma frase curta e natural para o cliente "
        f"citando obrigatoriamente os nomes exatos '{facts['original_name']}' e '{facts['replacement_name']}'."
    )

    original_id = facts.get("original_id", facts["original_name"])
    replacement_id = facts.get("replacement_id", facts["replacement_name"])
    cache_input = f"substituicao|{original_id}|{replacement_id}|{facts['method']}"
    text = _ask_llm(prompt, max_chars=500, cache_input=cache_input)
    if text is None:
        return fallback_text

    # A explicação deve citar os dois produtos reais envolvidos na troca.
    if facts["original_name"] not in text or facts["replacement_name"] not in text:
        return fallback_text

    return text
