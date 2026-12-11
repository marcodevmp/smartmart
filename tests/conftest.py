"""Configuração dos testes: nenhum teste deve usar a chave real do .env."""

import pytest

from smartmart.llm import explainer


@pytest.fixture(autouse=True)
def offline_llm(monkeypatch):
    """Força o fallback e limpa o cache para testes determinísticos e offline."""
    monkeypatch.setenv("SMARTMART_LLM_API_KEY", "")
    explainer._LLM_CACHE.clear()
