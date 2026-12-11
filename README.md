# SmartMart

## 1. SmartMart (Visão Geral e Pilares):

O SmartMart é um motor de recomendação contextual e resiliência para supermercados locais. Ele usa uma base sintética controlada para responder três perguntas concretas: o que combina com o carrinho, qual padrão de compra pode ser reaplicado e o que fazer quando um item está sem estoque.

A arquitetura é separada em camadas. No centro fica o núcleo puro em Python, com grafo, análise de cestas, clusterização, embeddings e regras de recomendação. Acima dele, a API FastAPI expõe operações enxutas. Na ponta, a interface Streamlit é cliente da API e organiza três abas: Carrinho e grafo, Playlists e histórico, Resiliência de estoque. A documentação técnica completa está em [docs/DOCUMENTACAO.md](docs/DOCUMENTACAO.md).

Os três pilares do produto são:

1. **Carrinho inteligente:** a Busca em Largura percorre o grafo com fila, conjunto de visitados e limite de profundidade. As regras de associação do Apriori, via `mlxtend`, complementam as relações declaradas com padrões observados nas cestas. As sugestões são ordenadas por relevância do sinal, oferta, estoque e preferência do usuário, com motivo explícito para cada uma.
2. **Playlists de compra:** o KMeans agrupa cestas históricas, os itens presentes em pelo menos 50% de um grupo formam a playlist, e o LLM ativo escreve nome e descrição a partir desses fatos. Quando o usuário edita a playlist aplicada, pesos são ajustados de forma incremental na próxima aplicação.
3. **Resiliência de estoque:** quando um item está sem estoque, o sistema procura uma aresta `SUBSTITUTES` no grafo, recorre à similaridade de cosseno entre embeddings com filtros de categoria, unidade e embalagem, e entrega uma explicação em linguagem natural. Sem chave de API ou em caso de falha, um texto determinístico assume a explicação.

## 2. Estrutura do Projeto:

```text
.
├── .env.example
├── pyproject.toml
├── docs/
│   └── DOCUMENTACAO.md          # Documentação técnica e decisões de arquitetura
├── src/
│   └── smartmart/
│       ├── __init__.py
│       ├── api.py               # Endpoints REST da aplicação (FastAPI)
│       ├── config.py            # Configurações e variáveis de ambiente
│       ├── analysis/            # Apriori, clusterização KMeans e embeddings
│       ├── data/                # Catálogo base e histórico sintético de cestas
│       ├── graph/               # Construção do grafo NetworkX e travessia BFS
│       ├── llm/                 # Adaptador opcional de LLM com cache e fallback
│       ├── recommendations/     # Motor de sugestão, playlists e substituições
│       ├── state/               # Persistência local dos pesos aprendidos
│       └── visualization/       # Exportação do grafo interativo em Pyvis
├── ui/
│   └── app.py                   # Interface web em três abas (Streamlit)
└── tests/                       # Suíte de testes automatizados (pytest)
```

## 3. Instalação e Configuração da API Key (LLM):

Instale as dependências com `uv`:

```bash
uv sync
```

Copie o exemplo de configuração e preencha as variáveis no arquivo local:

```bash
cp .env.example .env
```

Exemplo de conteúdo para um provedor compatível com OpenAI, sem chave real:

```text
SMARTMART_LLM_API_KEY=sua-chave-aqui
SMARTMART_LLM_BASE_URL=https://api.groq.com/openai/v1
SMARTMART_LLM_MODEL=openai/gpt-oss-20b
SMARTMART_API_URL=http://localhost:8000
```

Para o Google AI Studio, use a URL base `https://generativelanguage.googleapis.com/v1beta/openai/` com um modelo compatível. A chave é opcional: sem `.env`, com chave vazia ou em caso de falha de rede, o sistema continua funcionando com respostas determinísticas (fallback) e cache em memória para não repetir chamadas.

## 4. Embeddings e Geração do Grafo Interativo:

Os embeddings usam o modelo `paraphrase-multilingual-MiniLM-L12-v2` em CPU. O comando abaixo usa `get_product_embeddings()` para aquecer o cache em `data/embedding_cache.json`:

```bash
uv run python -c "from smartmart.analysis.embeddings import get_product_embeddings; resultado = get_product_embeddings(); print(resultado['model_name'], len(resultado['products']))"
```

```bash
uv run python -m smartmart.visualization.graph_view
```

O grafo interativo gerado com Pyvis aparece na primeira aba da interface Streamlit, que converte `build_pyvis_network()` em HTML e renderiza com `st.iframe`. A API expõe as relações em `/relations` e as contagens em `/graph/summary`; nesta versão não há endpoint `/graph/html`. Para salvar um arquivo local:

```bash
uv run python -m smartmart.visualization.graph_view
```

O comando cria `smartmart_graph.html` na raiz do projeto, com os nós e arestas reais do grafo.

## 5. Executando a API, a Interface e os Testes:

```bash
uv run pytest -q
uv run uvicorn smartmart.api:app --reload
uv run streamlit run ui/app.py
```

A API sobe em `http://localhost:8000`, a documentação interativa fica em `/docs`, e a interface Streamlit abre em `http://localhost:8501`.
