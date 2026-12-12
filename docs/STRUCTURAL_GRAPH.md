# Structural Graph — guia experimental

Projeção física derivada, não autoritativa. A autoridade continua em SEMANTIC_GIT.md. A entrega inicial de root:CHANGE-025 permanece em validação.

## Filosofia

Git identifica a origem física. O grafo local torna dependências e expressões consultáveis; FINDINGS guarda descobertas materiais; R/D/O governa o significado. Structural Diff não é prova de equivalência, nem Semantic Diff. V1/V2 podem coexistir em um único SQL: declare o alinhamento dos componentes por papel, sem inferir pela ordem de commits.

## Uso

Python 3.10+; somente biblioteca padrão para manifest. Extração SQL experimental requer SQLGlot (instalar em ambiente isolado: uv pip install --python /caminho/venv/bin/python sqlglot==28.10.1). O build não executa dbt, não conecta à engine, não interpreta Jinja e não envia dados à rede. Usar manifest v12 já gerado.

    python _scripts/semantic_git.py graph build --manifest /caminho/target/manifest.json --select exec_prog
    python _scripts/semantic_git.py graph validate SNAPSHOT_ID
    python _scripts/semantic_git.py graph query SNAPSHOT_ID NODE_ID --depth 4 --limit 80
    python _scripts/semantic_git.py graph impact SNAPSHOT_ID NODE_ID
    python _scripts/semantic_git.py graph export SNAPSHOT_ID --output graph.html --html

Para extrair projeções e operações, acrescente --sql ao build, após instalar SQLGlot. Com --project-dir, o build confere o raw_code dos modelos locais no recorte contra os arquivos fornecidos. Sem esse parâmetro, a identidade é a do artefato manifest, não um commit comprovado. O --db precede o subcomando; o padrão é .semantic-graph/graph.sqlite na raiz do Semantic Repository.

    python _scripts/semantic_git.py graph diff SNAPSHOT_A SNAPSHOT_B --output diff.html --html
    python _scripts/semantic_git.py graph variant SNAPSHOT_ID --label V1 --anchor executado=NODE_V1 --anchor programado=NODE_V1_DEN > v1.json
    python _scripts/semantic_git.py graph variant SNAPSHOT_ID --label V2 --anchor executado=NODE_V2 --anchor programado=NODE_V2_DEN > v2.json
    python _scripts/semantic_git.py graph variant-diff v1.json v2.json --output variants.html --html

Os IDs são obtidos no export, não inventados. Os papéis devem ser explicitamente alinhados. A seleção de variante é limitada; ampliar o escopo ou investigar fontes quando necessário. A projeção compara expressões por papel, não prova igualdade semântica.

## Implementação inicial e limites

- SQLite transacional, snapshots independentes, JSON canônico e fingerprint; relações com endpoints e evidência, stubs externos, travessia com limites.
- Adaptador manifest: resources e depends_on, comparação com parent_map, relações tipadas, cobertura por recurso. O build por nome seleciona raízes e expande dependências declaradas; não descobre SQL hardcoded não declarado.
- Adaptador SQLGlot opcional: CTEs, subqueries, projeções, CASE, fórmulas, agregações, janelas, filtros e predicados JOIN. A expansão de wildcard simples exige uma única origem de esquema demonstrado. A ligação entre modelos exige dependência declarada e relação física totalmente qualificada, única e compatível com a projeção compilada. Escopos correlacionados, aliases de cláusula e esquemas desconhecidos podem produzir fronteiras explícitas. A versão 28.10.1 foi validada com fixtures. Erros de parsing ou comandos opacos são registrados na cobertura e descartam as observações SQL parciais daquele recurso. Os locators apontam para a AST do SQL compilado no manifest.
- HTML standalone, seleção de visão, busca e inspeção. Projeção de visualização tem limite explícito. Não publicar HTML que contenha fontes reais.
- Proveniência v0.3.0: hash do manifest, verificação opcional de fontes brutas contra commit Git, aceitando apenas equivalência CRLF/LF no vínculo Git. O hash bruto do arquivo e o hash do blob permanecem distintos. O vínculo abrange as fontes efetivamente verificadas, não certifica o manifest ou o SQL compilado.
- Regeneração: validate com --manifest reconstrói usando o escopo e as opções registradas e exige igualdade canônica. Sem esse argumento, verifica a integridade persistida. Para snapshot vinculado a Git, informe --project-dir. Snapshots produzidos com versões incompatíveis de extrator precisam ser reconstruídos; não force comparações. Projeções antigas também devem ser regeneradas.
- Diff de variantes: diferença da expressão e diferença de dependências são dimensões separadas. Recurso presente fora do recorte não é remoção comprovada. Fronteiras não resolvidas ficam explícitas. O filtro --kind limita o tipo de aresta percorrido.
- Alinhamento avançado e fechamento de lineage e avaliação independente de compreensão continuam pendentes. Nenhuma verificação estrutural equivale a validação da regra de negócio.

Exemplo de vínculo e regeneração:

    python _scripts/semantic_git.py graph build --manifest /projeto/target/manifest.json --project-dir /projeto --git-ref HEAD --select exec_prog
    python _scripts/semantic_git.py graph validate SNAPSHOT_ID --manifest /projeto/target/manifest.json --project-dir /projeto
    python _scripts/semantic_git.py graph impact SNAPSHOT_ID NODE_ID --kind feeds

O HTML separa vizinhos e evidências por lado da comparação; a união visual do diff é contexto, não um snapshot adicional. Busca e filtros atuam na lista; o desenho apresenta um recorte limitado. Consulte [o protocolo de benchmark](STRUCTURAL_GRAPH_BENCHMARK.md) antes de atribuir ganhos ao grafo.

## Testes

    python -m unittest discover -s _scripts -p test_structural_graph.py -v

Sem SQLGlot, o teste do adaptador é explicitamente pulado. Rodar também as regressões da CLI e das capacidades existentes antes de RECONCILED. Nenhum teste local de expressão comprova resultados históricos do Snowflake.

### Projeto sem manifest

Com PyYAML 6.0.3 instalado no ambiente isolado, o fallback inventaria SQL em `model-paths`, lê declarações YAML de fontes e registra chamadas literais de `ref` e `source` em saídas Jinja diretas. A cobertura é `PARTIAL_STATIC`. Uma chamada observada pode estar sob controle condicional e a resolução se restringe aos arquivos locais. Expressões dinâmicas e nomes duplicados permanecem como fronteiras explícitas.

    python _scripts/semantic_git.py graph build --project-dir /projeto --select exec_prog
    python _scripts/semantic_git.py graph validate SNAPSHOT_ID --project-dir /projeto

O diff inclui o script de edição da AST de instruções modificadas quando a versão instalada do SQLGlot corresponde à registrada no snapshot. A classificação cosmética se refere à AST normalizada da instrução. Movimentos sugeridos pelo algoritmo são candidatos. Guarde o diff físico e os locators para investigar a correspondência e o impacto.

O campo `potential_column_impact` apresenta caminhos downstream observados para projeções alteradas em cada snapshot. Cada alvo inclui um caminho mais curto partindo de uma projeção afetada. Referências sem resolução ficam na cobertura e podem limitar o alcance.

O HTML de variantes abre pela comparação dos papéis. Expressões, evidências e dependências ficam disponíveis em seções expansíveis. Na visão de snapshot, a navegação começa por grupos de recursos e abre as operações internas do modelo selecionado.

Uma movimentação de AST confirmada exige que o SQLGlot observe a mudança de posição e que a subárvore exata ocorra uma única vez em cada instrução. Ocorrências repetidas e sugestões heurísticas aparecem como candidatas com a razão da incerteza. Uma inserção que só desloca itens existentes mantém a classificação de inserção.
