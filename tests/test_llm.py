"""Testes do adaptador de LLM (sem rede: fallback, mock e erro do SDK)."""

from openai import OpenAIError

from smartmart.llm import explainer


def fake_client(content):
    """Cria uma classe falsa com a mesma forma do cliente oficial."""

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = FakeChat(content)

    return FakeClient


class FakeChat:
    """Parte ``chat`` do cliente, com ``completions.create``."""

    def __init__(self, content):
        self.completions = FakeCompletions(content)


class FakeCompletions:
    """Devolve uma resposta no formato usado pelo adaptador."""

    def __init__(self, content):
        self.content = content

    def create(self, **kwargs):
        message = type("Mensagem", (), {"content": self.content})()
        choice = type("Escolha", (), {"message": message})()
        return type("Resposta", (), {"choices": [choice]})()


class ClientWithError:
    """Cliente que levanta OpenAIError, como aconteceria sem rede."""

    def __init__(self, **kwargs):
        self.chat = ChatWithError()


class ChatWithError:
    def __init__(self):
        self.completions = CompletionsWithError()


class CompletionsWithError:
    def create(self, **kwargs):
        raise OpenAIError("falha de conexão simulada")


def test_no_api_key_returns_fallback(monkeypatch):
    monkeypatch.setenv("SMARTMART_LLM_API_KEY", "")

    name = explainer.name_playlist(
        {"item_names": ["Arroz"], "item_ids": ["p_arroz"]}, "Compra semanal"
    )
    explanation = explainer.explain_substitution(
        {
            "original_name": "Leite integral",
            "replacement_name": "Leite desnatado",
            "method": "grafo",
            "similarity": None,
        },
        "Explicação determinística",
    )

    assert name == "Compra semanal"
    assert explanation == "Explicação determinística"


def test_mocked_response_accepted_with_real_facts(monkeypatch):
    monkeypatch.setenv("SMARTMART_LLM_API_KEY", "chave-fake")
    monkeypatch.setattr(
        explainer,
        "OpenAI",
        fake_client("Leite desnatado substitui Leite integral por equivalência."),
    )

    result = explainer.explain_substitution(
        {
            "original_name": "Leite integral",
            "replacement_name": "Leite desnatado",
            "method": "grafo",
            "similarity": None,
        },
        "Fallback",
    )
    assert result.startswith("Leite desnatado")


def test_llm_cannot_invent_ids_or_products(monkeypatch):
    monkeypatch.setenv("SMARTMART_LLM_API_KEY", "chave-fake")
    monkeypatch.setattr(
        explainer,
        "OpenAI",
        fake_client("Compra com p_arroz e Produto Inventado"),
    )

    name = explainer.name_playlist(
        {"item_names": ["Arroz branco"], "item_ids": ["p_arroz"]}, "Fallback seguro"
    )
    explanation = explainer.explain_substitution(
        {
            "original_name": "Leite integral",
            "replacement_name": "Leite desnatado",
            "method": "grafo",
            "similarity": None,
        },
        "Fallback seguro",
    )

    assert name == "Fallback seguro"
    assert explanation == "Fallback seguro"


def test_sdk_error_returns_fallback(monkeypatch):
    monkeypatch.setenv("SMARTMART_LLM_API_KEY", "chave-fake")
    monkeypatch.setattr(explainer, "OpenAI", ClientWithError)

    description = explainer.describe_playlist(
        {"item_names": ["Arroz"], "categories": ["Grãos"], "basket_count": 5},
        "Descrição determinística",
    )
    assert description == "Descrição determinística"
