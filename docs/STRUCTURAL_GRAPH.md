# Structural Graph — guia experimental

Projeção física derivada, não autoritativa. A autoridade continua em SEMANTIC_GIT.md. A entrega inicial de root:CHANGE-025 permanece em validação.

## Filosofia

Git identifica a origem física. O grafo local torna dependências e expressões consultáveis; FINDINGS guarda descobertas materiais; R/D/O governa o significado. Structural Diff não é prova de equivalência, nem Semantic Diff. V1/V2 podem coexistir em um único SQL: declare o alinhamento dos componentes por papel, sem inferir pela ordem de commits.

## Uso

Python 3.10+; somente biblioteca padrão para manifest. Extração SQL experimental requer SQLGlot (instalar em ambiente isolado: python -m pip install sqlglot). O build não executa dbt, não conecta à engine, não interpreta Jinja e não envia dados à rede. Usar manifest v12 já gerado.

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
- Adaptador SQLGlot opcional: AST de SQL compilado, escopos, CTEs, projeções, CASE, agregações, janelas, joins e filtros. Resolução de colunas é conservadora e parcial; referências não resolvidas são registradas. Não há expansão completa de SELECT *, lineage entre modelos ou correspondência AST sofisticada. SQLGlot ainda precisa ser validado em ambiente com a dependência.
- HTML standalone, seleção de visão, busca e inspeção. Projeção de visualização tem limite explícito. Não publicar HTML que contenha fontes reais.
- Proveniência inicial baseada no hash do manifest; vínculo Git, verificação completa de cobertura, fallback Jinja estático, normalização de mudanças cosméticas, alinhamento avançado de operações, fechamento de lineage e avaliação independente de compreensão permanecem tarefas do CHANGE-025. O comando validate verifica integridade do snapshot armazenado; regeneração comparativa requer um novo build. Não equivale a validação de regra de negócio.

## Testes

    python -m unittest discover -s _scripts -p test_structural_graph.py -v

Sem SQLGlot, o teste do adaptador é explicitamente pulado. Rodar também as regressões da CLI e das capacidades existentes antes de RECONCILED. Nenhum teste local de expressão comprova resultados históricos do Snowflake.
