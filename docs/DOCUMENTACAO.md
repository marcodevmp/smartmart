# SmartMart

## 1. Visão Geral e Arquitetura

O SmartMart é um **motor de recomendação contextual e resiliência para supermercados locais**. Ele não tenta prever o futuro nem substituir um sistema de gestão. Ele responde a perguntas bem concretas: *"o que combina com o que já está no carrinho?"*, *"qual padrão de compra posso reaplicar?"* e *"o que faço quando falta estoque?"*.

Os experimentos usam uma **base sintética controlada**. Isso não é um detalhe burocrático: é o que permite validar cada algoritmo com entradas conhecidas, reproduzir os mesmos resultados de forma determinística e evitar qualquer conclusão indevida sobre clientes reais.

A arquitetura foi mantida deliberadamente desacoplada. No centro existe um **núcleo puro em Python**, com grafo, análise de cestas, clusterização, embeddings e regras de recomendação. Esse núcleo não sabe se há servidor, navegador ou interface. Acima dele, uma **API FastAPI** expõe as operações como endpoints enxutos. Acima da API, a **UI Streamlit** é apenas um cliente em três abas: *Carrinho e grafo*, *Playlists e histórico* e *Resiliência de estoque*.

Essa separação também define o limite do projeto: o grafo é a estrutura de conhecimento, a API é a ponte, e a interface é a vitrine. Nenhuma delas reimplementa a outra.

## 2. Modelagem de Dados e Knowledge Graph

O Knowledge Graph é um **grafo simples, não direcionado e heterogêneo**, modelado em `NetworkX`. Formalmente, temos **G = (V, E)**, em que **V** é o conjunto de vértices e **E** o conjunto de arestas. o "simples" significa que não há arestas paralelas nem laços; "heterogêneo" significa que os vértices pertencem a tipos diferentes; "não direcionado" significa que a travessia funciona nos dois sentidos.

Os três tipos de vértice são:

- **Produto**: um item do catálogo, com identificador estável, nome, descrição e atributos comerciais;
- **Categoria**: o agrupamento ao qual o produto pertence, separado das relações de compra;
- **Receita**: uma ocasião de uso (churrasco, almoço de domingo, café da manhã) que reúne produtos com intenção de uso comum.

As arestas são **tipadas**, e é o tipo que carrega o significado:

- `BELONGS_TO` liga produto a categoria e mantém a hierarquia classificatória fora das relações comerciais;
- `COMPLEMENTS` liga produtos que combinam entre si, como arroz e feijão;
- `SUITABLE_FOR` liga um produto a uma receita da qual ele é ingrediente;
- `SUBSTITUTES` registra uma equivalência funcional declarada explicitamente; não é inferência estatística, é curadoria.

Uma decisão importante na modelagem é por que **estoque, preço e oferta não são arestas**. Eles não descrevem uma relação estrutural, mas estados voláteis de um produto. Se o estoque virasse aresta, cada atualização de inventário reescreveria a topologia do grafo. Mantê-los como atributos de nó preserva a estabilidade da estrutura e deixa a pergunta "o que é conhecimento?" separada de "o que é estado?". O peso das arestas complementares segue a mesma lógica: é um valor demonstrativo de 0 a 1 para ordenar recomendações, não probabilidade calculada.

Para inspeção visual, o mesmo grafo real é convertido para `Pyvis` e aparece na primeira aba da interface, com produtos, categorias e receitas em estilos distintos e o rótulo de cada relação na aresta. Não há grafo decorativo: o que aparece na tela sai diretamente do `NetworkX`.

## 3. Pilar 1: Carrinho Inteligente

A cada item adicionado ao carrinho, o sistema procura vizinhos no grafo. A ferramenta escolhida foi a **Busca em Largura (BFS)** justamente por ser clara e previsível: usamos uma fila (`deque`), um conjunto `visited` e um limite de profundidade. O conjunto `visited` evita repetir nós e impede que um ciclo prenda a busca; o limite de profundidade impede que uma consulta pequena varra o catálogo inteiro. O resultado traz o caminho percorrido e a relação encontrada, o que permite dizer ao usuário *"combina com a picanha"* em vez de apenas mostrar um produto sem contexto.

A BFS sozinha, porém, só enxerga relações declaradas. Para capturar padrões que não foram mapeados manualmente, entram as **regras de associação do Apriori**, via `mlxtend`. As cestas são convertidas em uma tabela binária; a cada itemset frequente, calculamos três números:

- **suporte**: a fração das cestas que contêm aquele conjunto de itens;
- **confiança**: entre as cestas que têm o antecedente, quantas também têm o consequente;
- **lift**: a confiança dividida pelo suporte do consequente, indicando se a coocorrência está acima do que seria esperado pelo acaso dentro daquela base.

Esses números merecem uma ressalva importante: eles descrevem **coocorrência histórica**, não acurácia do recomendador e muito menos causalidade. Comprar arroz não *causa* a compra de feijão; os dados apenas mostram que os dois aparecem juntos com frequência na base sintética.

Quando as duas fontes apontam para o mesmo produto, as justificativas são agrupadas. A ordenação final é **lexicográfica**, não uma soma de pesos opaca: primeiro vem a força do sinal que trouxe o candidato (peso da aresta, confiança da regra ou similaridade), depois a oferta ativa, depois o estoque disponível e, por fim, a preferência do usuário. Produto sem estoque sequer entra na lista. O efeito é um ranking transparente, que pode ser auditado e explicado linha por linha.

## 4. Pilar 2: Playlists de Compra

Aqui a pergunta muda: em vez de "o que combina com este item?", passamos a "que padrão de compra se repete?". O **KMeans** agrupa as cestas históricas por similaridade de composição. Fixamos a semente aleatória para que os resultados sejam reproduzíveis e escolhemos cinco grupos porque a base foi construída com cinco padrões reconhecíveis. Os números dos clusters não recebem significado próprio: o cluster 0 não é melhor nem pior que o cluster 3.

Dentro de cada grupo, calculamos a frequência de cada produto. Itens presentes em pelo menos **50%** das cestas daquele grupo viram a playlist. A partir daí, o **LLM ativo** entra com uma participação bem limitada: ele recebe apenas os fatos já calculados (nomes dos itens, categorias e quantidade de cestas) e devolve um nome curto e uma descrição em linguagem natural. Ele não escolhe produtos, não altera frequências e não inventa ocasiões. Se não houver chave de API ou se a chamada falhar, nomes determinísticos derivados do próprio conteúdo assumem o lugar.

O aprendizado é igualmente simples de manter. Quando o usuário aplica uma playlist e edita o carrinho, registramos a diferença: item mantido ganha um pouco de peso, item removido perde um pouco, item adicionado ganha um pouco. Na próxima aplicação, esses pesos apenas reordenam os produtos. Não há treinamento de modelo nem caixa-preta: há uma regra pequena, auditável e fácil de ajustar.

## 5. Pilar 3: Resiliência de Estoque

Este pilar é o que garante que o carrinho nunca "quebre". Quando um item da playlist ou do carrinho está com estoque zero, a decisão segue uma cascata curta.

Primeiro procuramos uma aresta `SUBSTITUTES` saindo do produto. Se existir e o vizinho tiver estoque, a troca está resolvida por conhecimento explícito, pois alguém já declarou que aqueles produtos são equivalentes.

Se não houver aresta, recorremos à **similaridade de cosseno entre embeddings**. Cada produto é descrito pelo nome, pela descrição e pela categoria; o modelo `paraphrase-multilingual-MiniLM-L12-v2` transforma esse texto em vetor e rodamos em CPU. A similaridade ordena os candidatos, mas **não decide sozinha**: antes de aceitar um substituto, exigimos mesma categoria, mesma unidade e mesmo tamanho de embalagem, além de estoque disponível. Um texto parecido não pode transformar um pote de 200 g em um saco de 5 kg.

A terceira etapa é a comunicação. O LLM recebe os fatos da troca (produto original, substituto, método e, quando aplicável, a similaridade) e redige uma explicação curta. Duas proteções evitam alucinação: a resposta precisa citar os dois produtos reais e não pode conter identificadores técnicos; se não passar nessa validação, usamos o texto determinístico. As respostas ficam em um **cache em memória** indexado pelo modelo e pelo conteúdo da entrada, então a mesma playlist ou a mesma substituição não gera duas chamadas ao provedor. Sem chave de API ou em caso de `OpenAIError`, o fallback determinístico assume sem interromper o fluxo de compra. O item continua no carrinho, marcado como indisponível quando não há substituto; nunca desaparece silenciosamente.

## 6. Decisões de Projeto (MVP vs. Escala em Produção)

Para o MVP, escolhemos o menor custo operacional que ainda permitisse demonstrar os conceitos. `NetworkX` mantém o grafo em memória e evita instalar um banco de grafos para 73 vértices. Os embeddings rodam em CPU, sem GPU e sem serviço dedicado. O estado aprendido e os acréscimos de catálogo ficam em `JSON` local, legíveis e editáveis à mão. O LLM é opcional: a demonstração completa funciona sem chave e sem rede. Cada uma dessas escolhas existe porque o objetivo aqui é **explicar e validar o algoritmo**, não operar uma loja em escala.

Em produção, a mesma arquitetura mudaria de aspecto sem trair a modelagem. O catálogo e o histórico iriam para **PostgreSQL com `JSONB`**, combinando colunas estáveis para consultas com a flexibilidade dos atributos variáveis dos produtos. A busca vetorial sairia do cálculo direto de cosseno e passaria a **pgvector**, com índice para consultas rápidas sobre um catálogo grande. As travessias multi-hop, hoje resolvidas em memória com BFS, migrariam para **Neo4j**, onde relações tipadas e consultas por padrão são nativas. O núcleo continuaria com as mesmas funções; apenas a implementação de persistência e de consulta mudaria de lugar. É essa separação que torna a discussão de escala uma extensão, e não uma reescrita.

## 7. Execução e Validação

Para rodar o projeto, use `uv`:

```bash
uv sync
uv run pytest -q
uv run uvicorn smartmart.api:app --reload
uv run streamlit run ui/app.py
