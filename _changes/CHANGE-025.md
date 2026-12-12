change: CHANGE-025
status: RECONCILED
base_commit: 26cb4fd1f6b436a8a2a139e6f4ce0ca5e5c6ece4
approved_semantic_commit: 7676f8740e5b4b708f734f1760fd997360fe1d37
approval_scope:
  - _changes/CHANGE-025.md
reason: Tornar a investigação física de implementações reproduzível e navegável entre versões, reduzindo a redescoberta pela IA e sustentando explicações humanas de diferenças comportamentais com evidências.
namespace: root
branch: change/root/CHANGE-025-structural-graph

# CHANGE-025 - Structural Graph versionado

## Intenção e filosofia

Propor uma capacidade nativa do Semantic Git que transforme snapshots físicos de implementações em grafos estruturais persistentes, consultáveis e comparáveis. A expectativa é que a IA deixe de reconstruir inventários e dependências em cada investigação e concentre seu trabalho em interpretar comportamento, verificar regras e explicar mudanças.

**Git registra o que mudou fisicamente; Structural Graph organiza onde e como a estrutura mudou; FINDINGS preserva descobertas materiais; R/D/O governa o significado; Semantic Diff expressa sua transformação.** Nenhum desses artefatos substitui o outro.

A proposta preserva a filosofia do Semantic Git: determinístico antes de interpretativo, evidência antes de afirmação, identidade antes de similaridade, aprovação humana antes de autoridade. Um grafo de código não é uma ontologia de negócio nem comprova equivalência semântica. Um nó alterado não significa necessariamente regra alterada; um nó intacto pode produzir resultado diferente se uma dependência mudar.

O grafo é uma projeção física derivada e regenerável, sem autoridade normativa. Persistência evita trabalho repetido, não cria histórico semântico paralelo. A capacidade não redefine o índice semântico da seção 33, FINDINGS da seção 32, o Semantic Diff das seções 9–10, nem as regras de aprovação das seções 13.8 e 24.4.

## Semantic Diff

### REQUIREMENTS

**ADD**

- **R-A** - O Semantic Git deve poder materializar, para uma implementação e um snapshot de origem inequivocamente identificados, uma representação estrutural navegável, reproduzível, derivada e não autoritativa.
- **R-B** - Toda afirmação estrutural material deve ser rastreável a evidência original ou metadado nativo identificado, com método de extração, escopo, versão e localizador suficientes para reabertura.
- **R-C** - A representação deve distinguir relações observadas, resolvidas deterministicamente, não resolvidas e não suportadas; ausência de uma relação no grafo não comprova sua inexistência quando a cobertura for incompleta.
- **R-D** - Deve ser possível comparar dois snapshots isolados, identificar alterações em nós, propriedades e relações, distinguir alterações físicas diretas de impactos potenciais transitivos e reabrir evidências das duas origens.
- **R-E** - A comparação deve preservar identidade, proveniência e aplicabilidade por snapshot, não confundindo refs físicas com versões semânticas nem inferindo correspondência ambígua de entidades.
- **R-F** - A investigação semântica deve poder receber um subgrafo limitado e evidenciado com contexto relevante, sem depender do carregamento integral do projeto nem substituir a reabertura de fontes.
- **R-G** - A capacidade deve admitir adaptadores independentes por tecnologia, com cobertura e limitações explícitas, privilegiando fontes nativas sobre inferência.
- **R-H** - A estrutura derivada deve poder ser invalidada e reconstruída sem perda de verdade semântica; FINDINGS, índice semântico, compiled context, publicação e R/D/O mantêm seus contratos existentes.
- **R-I** - Deve existir uma projeção humana de comparação que permita distinguir o que mudou, o que pode ser afetado e o que permanece desconhecido, com acesso às evidências. A explicação de diferença de comportamento, quando produzida, deve distinguir observação, interpretação e hipótese, não promover automaticamente regras.
- **R-J** - A capacidade deve ser validada com fixtures controladas e um estudo de caso real de engenharia de dados, demonstrando isolamento de snapshots, cobertura, fidelidade, utilidade investigativa e limites de conclusão.

### DECISIONS

**ADD**

- **D-A** - Adotar um property graph versionado, inspirado em Code Property Graph (Joern) e em técnicas de correspondência estrutural (GumTree), sem exigir implementação completa de AST/CFG/PDG, nem incorporar essas ferramentas como dependências obrigatórias. Atende R-A, R-D e R-G.
- **D-B** - Usar SQLite local, transacional, com tabelas de snapshots, nodes, edges, evidence e coverage; JSON canônico como formato de intercâmbio verificável. A localização proposta é cache auxiliar no workspace, fora de R/D/O, _memory e _index, configurável e ignorada pelo Git por padrão. Não versionar o banco como nova fonte de verdade. Atende R-A, R-H.
- **D-C** - Identificar snapshot por origem lógica do projeto, commit Git imutável quando disponível, fingerprint de fontes/artefatos/configuração e versão do schema/extrator. Para ZIP sem Git, registrar hash e identidade de artefato, sem fabricar commit. Recusar mistura silenciosa de checkout, manifest e código de origens incompatíveis. Atende R-B, R-E.
- **D-D** - Identificar cada nó por chave canônica tipada e escopo da implementação (dbt unique_id, identidade qualificada de símbolo ou caminho normalizado); separar identidade lógica, identidade da ocorrência no snapshot, hash bruto e fingerprint estrutural. Relações possuem tipo e endpoints no mesmo snapshot. CTEs e operações usam escopo qualificado; colisão, movimento ou rename sem correspondência demonstrável permanece ambíguo. Atende R-C, R-D, R-E.
- **D-E** - No MVP dbt, usar manifest.json como fonte prioritária de models/sources/seeds/snapshots/tests/macros/exposures quando presentes; usar SQLGlot com dialeto declarado para SQL compilado e/ou SQL sem Jinja, mantendo raw SQL original e mapa de proveniência. Não interpretar Jinja como SQL comum, nem executar macros arbitrárias automaticamente. Tree-sitter é opção para adaptadores futuros, não requisito do MVP. Atende R-B, R-C, R-G.
- **D-F** - Modelar direção uniforme de fluxo de dependência: produtor → consumidor (feeds/dependency); separar containment (pai → filho), reads_from, calls, column_derivation, filters, joins, aggregation e outras relações tipadas conforme evidência. Consultas de impacto percorrem somente tipos permitidos em direção definida, não todas as arestas indiscriminadamente. Atende R-D, R-F.
- **D-G** - Definir diff como comparação de identidade, propriedades estruturais e arestas canônicas: ADDED, REMOVED, MODIFIED, UNCHANGED e correspondência UNRESOLVED; mudanças de texto bruto sem mudança da projeção estrutural são registráveis separadamente. MOVED/RENAMED só com evidência suficiente; candidato heurístico não altera identidade oficial. Classificar impactos como potencialmente afetados, com caminhos explicáveis e limites. Atende R-D, R-E.
- **D-H** - Tratar cobertura como contrato: total de candidatos, processados, ignorados por regra, não suportados, erros de parse e referências externas/não resolvidas. Falha de integridade bloqueia consulta confiável; cobertura parcial permite consulta explicitamente parcial, sem declarar completude. Atende R-C, R-F.
- **D-I** - Expor graph build, validate, query, diff, impact e export pela CLI canônica python _scripts/semantic_git.py, sem alterar comandos existentes. Seleção de contexto por raízes explícitas, direção, relações, profundidade e orçamento, com fronteiras e truncamento registrados. Atende R-F, R-H.
- **D-J** - Entregar visualizador HTML standalone com dados JSON exportados, seleção de snapshot, overlay/side-by-side, filtros de status, busca, nó selecionável, caminhos de impacto e evidência; sem dependências remotas no MVP. Visualização é projeção fiel, não fonte de verdade. Atende R-I.
- **D-K** - Manter separação entre Structural Diff (determinístico), comparação comportamental (investigação apoiada por evidência e witnesses) e Semantic Diff governado. Consumir graph sob demanda em semantic-reconstruction e semantic-conceptual-review; semantic-memory retém somente descobertas que satisfaçam seus critérios. Nenhuma escrita em R/D/O ou FINDINGS automaticamente. Atende R-F, R-H, R-I.
- **D-L** - Adotar EXEC_PROG como primeiro experimento real, com V1 e V2 identificadas por evidência e não pela ordem de arquivos, branch ou datas. Permitir comparar variantes comportamentais coexistentes no mesmo snapshot físico, por projeções versionadas com identidade própria e escopo de raízes, operações e colunas; compartilhar somente dependências comprovadamente comuns. Baseline independente por variante, cenário de divergência e teste cego com e sem grafo. Sem acesso à engine, resultados executados em fixture não comprovam paridade de Snowflake. Atende R-J.

### OPERATIONS

**ADD**

- **O-A** - Definir contrato versionado de snapshots/nodes/edges/evidence/coverage, constraints e índices; criar módulo de armazenamento e interface de adaptadores. Testar endpoint órfão, colisão, transação interrompida e isolamento.
- **O-B** - Implementar ingestão determinística de manifest, verificando schema, project identity, unique_id, parent_map/child_map versus depends_on.nodes e inventário de recursos; distinguir macro, teste e exposição de dependência de dados. Preservar relações externas e erros.
- **O-C** - Implementar extração SQL em granularidade progressiva: statement, CTE, referência, projeção, JOIN/tipo/predicado, WHERE/HAVING/QUALIFY, GROUP BY, agregação, CASE, janela e expressões. Guardar localizadores no SQL realmente analisado, sem atribuir números de linha compilados ao arquivo raw; mapear origem raw quando verificável. Lineage de coluna somente quando resolvido; SELECT *, aliases, SQL dinâmico e macros não resolvidos permanecem explícitos.
- **O-D** - Materializar snapshots de modo atômico e idempotente; exportar JSON com ordenação e serialização estáveis, sem timestamps voláteis no fingerprint. Implementar validação de schema, integridade, fingerprint, cobertura e reprodutibilidade por regeneração; SQLite é cache, igualdade exigida na projeção canônica, não no arquivo binário.
- **O-E** - Implementar diff de nós, propriedades e arestas, preservando valores antes/depois, evidências e classificações. Impacto por travessia recursiva com deduplicação, proteção contra ciclos e caminhos verificáveis; distinguir alterações do próprio nó, dependência indireta e ausência de informação.
- **O-F** - Implementar query contextual e export do subgrafo com fronteiras, parâmetros, cobertura e versão. Integrar CLI e catálogo de capabilities, mantendo regressões de validate/index/compiled/publication.
- **O-G** - Implementar HTML offline sobre o export, exibindo legenda, versões físicas e semânticas quando conhecidas, diferenças, evidências e impactos. Renderizar apenas o recorte solicitado; agrupar sem apagar silenciosamente elementos; testar busca, seleção e fidelidade dos números.
- **O-H** - Após aprovação e autorização de implementação, atualizar SEMANTIC_GIT.md para normatizar a capacidade e seus limites, AGENTS.md para uso sob demanda, README.md/capabilities para interface pública, docs/STRUCTURAL_GRAPH.md para guia explicativo, skills pertinentes, .gitignore e testes. Não alterar CHANGEs arquivadas. ADRs propostas neste documento serão consolidadas sem instituir uma segunda especificação normativa.
- **O-I** - Criar fixtures com alterações controladas de filtro, JOIN, fórmula, dependência, remoção, alteração cosmética, rename ambíguo, macro não resolvida e consumidor indireto. Testar determinismo, correção do diff e impactos, isolamento, orçamento e falha explícita.
- **O-J** - Inventariar o material fornecido do dbt, identificar o limite físico e semântico de V1/V2 do EXEC_PROG, construir snapshots físicos separados quando as fontes diferirem ou projeções isoladas quando as variantes coexistirem no mesmo snapshot físico, recuperar fechamento upstream e downstream com tipos de dependência, registrar coverage e evidências, comparar operações internas e produzir HTML real de análise. Se faltar uma versão, gerar diagnóstico e solicitar evidência mínima, não simular sua existência.
- **O-K** - Validar comparação comportamental por casos representativos e de fronteira (população, temporalidade, status, exclusões, agregação, nulos, denominador zero e outros descobertos nas fontes), preservando o mesmo conjunto de inputs por versão. Usar engine original quando autorizado e disponível; senão separar análise estática de execução de fixtures.
- **O-L** - Avaliar o ganho da investigação por experimento controlado: mesma pergunta, modelo, escopo e orçamento; grupo baseline com acesso ao código e grupo com grafo e fontes; versões isoladas, sessões independentes, referência construída de evidência e revisão humana. Medir cobertura de mudanças materiais, falsos positivos, evidências verificáveis, custo/tempo e clareza. Não usar resposta de referência como alvo oculto no fluxo de produção.

## SPEC — arquitetura proposta (não aprovada)

### ADR 01 — Autoridade e limites

Status: proposta. Alternativas: ampliar SEMANTIC_INDEX ou colocar relações físicas em FINDINGS. Rejeitadas para este caso: o índice representa conhecimento governado e descoberta semântica, FINDINGS retém descobertas materiais, não inventário completo de SQL. O Structural Graph tem ciclo de vida próprio, vinculado às fontes físicas. A ligação opcional entre finding e evidência estrutural é um locator derivado, não uma nova regra.

### ADR 02 — Modelo e persistência

Status: proposta. CPG como modelo de inspiração; SQLite como armazenamento inicial (consulta recursiva, índices e transação), sem serviço de grafo dedicado. Alternativas JSON puro, NetworkX, Neo4j: JSON para transporte; NetworkX eventualmente para análise em memória; Neo4j só se volume, concorrência ou consultas justificarem. Não criar abstração genérica antes de validar o dbt.

Modelo lógico mínimo:

| Entidade | Chave e campos mínimos |
|---|---|
| snapshots | snapshot_id, project_key, source_ref/artefact_hash, input_fingerprint, extractor_versions, schema_version, dialect, completeness |
| nodes | snapshot_id + node_id, kind, qualified_name, parent_scope, raw_hash, structural_hash, properties |
| edges | snapshot_id + edge_id, src, dst, kind, properties, resolution |
| evidence | snapshot_id + evidence_id, subject_type/id, path, locator, input_hash, extractor, source_kind |
| coverage | snapshot_id + scope, candidates, processed, excluded, failed, unresolved, diagnostics |

IDs e hashes são calculados sobre serialização canônica; propriedades incidentais (timestamp, path absoluto de execução) não entram no fingerprint estrutural. O hash estrutural não é prova matemática de equivalência. Para variantes no mesmo snapshot físico, acrescentar uma projeção derivada identificada por snapshot_id + variant_id + selection_fingerprint, com anchors, nós/arestas selecionados, método, cobertura e evidências de correspondência. A relação entre duas variantes não implica que seus nós sejam o mesmo símbolo físico; o alinhamento comparativo precisa declarar papel equivalente, evidência e ambiguidades. O rótulo semântico de versão não deve ser inferido pela ferramenta. Relações externas usam stubs explícitos, nunca endpoints órfãos.

### ADR 03 — Adaptador dbt

Status: proposta. Preferir manifest associado ao snapshot. Quando ausente, permitir ingestão estática conservadora de ref/source Jinja literais e arquivos YAML, rotulada como cobertura parcial; não tratá-la como grafo compilado equivalente ao manifest. O manifesto isolado não prova a versão da fonte se não houver vínculo verificável. Quando geração for autorizada, usar ambiente isolado com versões de dbt, adapter, packages, target e vars controladas. Não executar dbt run/build em produção. dbt parse/compile pode depender de ambiente e compile pode executar consultas auxiliares; não presumir operação offline ou inofensiva. Sem credenciais e autorização, somente análise local.

### ADR 04 — Comparação e identidade

Status: proposta. Comparar dois snapshots completos e independentes no escopo definido, ou duas projeções de variantes explicitamente delimitadas sobre um mesmo snapshot. A comparação por variante requer alinhamento de operações e dependências de coluna, preservando os IDs físicos e as evidências; comparar o manifest consigo mesmo não detecta essas divergências. Dependências compartilhadas não devem introduzir regras exclusivas de uma variante no recorte da outra. Primeiro match de IDs, depois comparação de propriedades e relações; fingerprints ignoram formatação apenas quando parser comprova a normalização. GumTree inspira correspondências de árvores; algoritmo completo fica para depois. Renames ou movimentos sem comprovação são candidatos, não MODIFY silencioso. Registrar efeito potencial por caminhos; mudanças em dados, configuração externa e comportamento dinâmico podem escapar da análise estática.

### ADR 05 — Explicação e UX

Status: proposta. Separar uma projeção visual do grafo de uma explicação semântica. O HTML deve orientar do contexto geral ao detalhe, sem poluir o usuário com o DAG completo. Não substituir o delta normativo da seção 9.6 por prosa. Para uma operação modificada, mostrar antes/depois, expressão, caminho de impacto e evidências. Quando houver hipótese de comportamento, apresentar cenário e condição de divergência; quando houver witness, identificar entradas e resultados e sua origem.

Exemplo exclusivamente sintético:

```text
                     V1                          V2
source ──> staging ──> filtro A ──> KPI    source ──> staging ──> filtro B ──> KPI
                         MODIFIED ────────────────────────┘
                                      ↓
                         KPI e consumidores: impacto potencial
```

Interface esperada: selecionar V1, V2 ou diff; filtrar ADD/REMOVE/MODIFY/impacto; clicar em um nó; abrir expressão e evidência de cada versão; navegar caminhos upstream/downstream. Exemplo não representa nenhuma regra real do EXEC_PROG. Não publicar o HTML experimental anterior como prova do funcionamento da capacidade.

### ADR 06 — Validação e segurança

Status: proposta. Testes determinísticos antes de comparação por IA; execução de SQL somente em sandbox/ambiente autorizado, com inputs controlados. Nenhum dado corporativo, credencial, SQL real, manifest ou ZIP será copiado ao repositório Semantic Git; fixtures sintéticas no repo e relatório real sanitizado ou mantido localmente. Nunca registrar segredos em export. Não usar um resultado semântico esperado como verdade sem reabrir fonte/witness.

## PRD — expectativa para o EXEC_PROG

Pergunta central: dadas V1 e V2, o que realmente mudou na forma de apuração do indicador e quais visões podem receber consequências? O sistema deve fornecer a matéria-prima verificável para responder, não declarar sozinho o significado de negócio.

Entregáveis do experimento: inventário e mapa de versão com evidências; dois snapshots físicos ou duas projeções de variantes isoladas com proveniência; relatório de cobertura; diff de operações e dependências; caminhos de impacto; HTML navegável; relatório de diferenças comportamentais com exemplos quando comprovados; lista de gaps; medição comparativa baseline versus grafo.

## TODO — implementação em etapas

1. Contrato e fixtures mínimas; schema SQLite e validação.
2. Adaptador dbt manifest e fallback estático parcial; export canônico.
3. Extrator SQLGlot e evidência de CTE/operação; diff de propriedades e relações.
4. Impacto e query com recorte; interface CLI.
5. HTML standalone e casos controlados.
6. Piloto EXEC_PROG V1/V2; revisão independente, testes comparativos e correções.
7. Integração de skills e documentação normativa; regressões, reconciliação e revisão humana.

Não iniciar estas etapas enquanto o CHANGE permanecer DRAFT. A análise de viabilidade do ZIP em leitura é permitida e será registrada neste CHANGE sem publicar código ou conteúdo privado do dbt.

## Critérios de aceitação

- Dois builds do mesmo input e versão de extrator produzem JSON canônico idêntico; a troca de snapshot não altera o anterior.
- Toda aresta interna possui endpoints válidos; todo elemento material possui evidência; contagens fecham com inventário e exclusões explícitas.
- Em fixtures, 100% das alterações estruturais esperadas e dos caminhos de impacto conhecidos são identificados, sem atribuir mudança estrutural a formatação comprovadamente equivalente; sem aceitar correspondências ambíguas como fatos.
- Uma alteração de expressão sem mudança no DAG é detectada; alteração de dependência indireta afeta consumidores potenciais; ausência de parse não é rotulada UNCHANGED.
- O grafo pode ser eliminado e regenerado, sem tocar R/D/O, FINDINGS ou fontes originais.
- HTML mostra as mesmas diferenças e caminhos do JSON, permite acessar evidência de ambos os snapshots e opera offline.
- No EXEC_PROG, origem de V1/V2 e fronteira de escopo verificadas; se coexistentes, demonstrar que um único grafo físico permite duas projeções distintas e que o diff entre elas detecta operações que o diff do DAG de modelos não detectaria; cobertura incompleta reportada; cada diferença material afirmada com evidência das versões ou ausência comprovada. Nenhum resultado de execução inventado.
- Teste baseline versus grafo executado e relatado, sem promessa de ganho antecipado; revisão humana decide se melhora a compreensão.
- CLI e testes existentes permanecem funcionais. Gates do protocolo preservados. Sem merge ou promoção automática.

## Referências técnicas (inspiração, não dependências normativas)

- Code Property Graph: https://cpg.joern.io/
- GumTree: https://github.com/GumTreeDiff/gumtree
- dbt manifest: https://docs.getdbt.com/reference/artifacts/manifest-json
- dbt state selection: https://docs.getdbt.com/reference/node-selection/methods
- SQLGlot: https://github.com/tobymao/sqlglot
- SQLite recursive CTE: https://sqlite.org/lang_with.html
- Understand Anything: https://github.com/Egonex-AI/Understand-Anything
- Diagram Design: https://diagramdesign.dev/
- Superpowers: https://github.com/obra/superpowers

## Estado e próximo gate

DRAFT. Sem aprovação semântica ou autorização de implementação. AS-IS permanece intacto. Root é o namespace controlador da evolução do protocolo; MOP/EXEC_PROG é caso de uso, não mudança de regra de negócio do indicador. A CHANGE-022 existente está RECONCILED, não será alterada; o grafo não depende de nova alteração no compiled context, e eventual conflito de integração deverá ser verificado antes da implementação. Próximo gate: revisão humana deste contrato e preflight de autorização, após diagnóstico do caso real.

## Revisão de viabilidade — diagnóstico do piloto (somente leitura)

A inspeção local do arquivo de exemplo fornecido pelo responsável confirmou a presença de dois diretórios de projeto dbt, metadados de dependências, SQL compilado e histórico Git em um dos diretórios. O diretório de reestruturação não deve ser tomado automaticamente como V2. As variantes de cálculo V1, V2 e V3 coexistem na implementação do indicador: a comparação V1/V2 pretendida é entre regras de negócio implementadas em expressões distintas do mesmo modelo e posteriormente convertidas em linhas versionadas. Não é necessariamente uma comparação de commits.

Consequência arquitetural: um diff de DAG de modelos, ainda que perfeitamente implementado, pode resultar vazio. O MVP precisa de granularidade de expressão/coluna, fechamento de dependências internas e projeções de variante sobre um snapshot físico comum, além do diff entre snapshots Git. Essa extensão não confere significado de negócio automático ao grafo. A correspondência por papel (por exemplo, componentes homólogos) deve ser explicitamente evidenciada e revisável.

O recorte inicial de oito modelos identificados pelo nome do indicador no manifesto produziu, por travessia de parent_map/child_map, 35 recursos (29 modelos, 5 testes e 1 source) e 87 relações internas. Os 29 modelos upstream possuem SQL compilado e correspondência textual normalizada entre raw_code e arquivo do ZIP. Trata-se de cobertura preliminar do DAG declarado, não de todas as operações, macros, dependências externas, consumidores físicos ou dados históricos.

Foi observada diferença material em condições de contribuição para os componentes do indicador. A validação deverá incluir condições de cancelamento e classificação de status, valores nulos, fronteiras de elegibilidade, expurgo compartilhado, agregação e publicação congelada versus cálculo vivo. Não se conclui equivalência ou diferença quantitativa real sem witnesses/execução apropriada. A documentação de exemplo pode conter comentários históricos desatualizados; predicados executáveis e proveniência de congelamento prevalecem como evidência física, com revisão conceitual posterior.

Diagnóstico: viável para validar o grafo estrutural, projeções de variante, diff e caminhos de impacto localmente. A validação comportamental histórica completa é condicional à disponibilidade de dados ou fixtures representativas, ambiente autorizado e aderência da engine; o ZIP sozinho não garante resultados publicados. SQLGlot ainda não foi executado neste ambiente. Nenhum código, dado, SQL ou manifest do projeto externo foi incluído no repositório. Este diagnóstico não aprova o CHANGE nem inicia implementação.

Próximo gate: revisão humana de root:CHANGE-025; aprovação semântica com âncora e autorização explícita de implementação segundo a seção 13.8.

## Evidências de implementação — 2026-12-12

Estado efetivo: IN_PROGRESS. A aprovação humana foi registrada e a primeira implementação está na branch deste CHANGE. Não houve merge na main.

- Núcleo SQLite, manifest v12, exportação JSON, comparação de snapshots, travessia de impacto, projeções por papel, HTML offline, CLI e integração documental implementados.
- Nove testes dedicados executados localmente: oito passaram; um teste do adaptador SQLGlot foi pulado porque a biblioteca não está disponível e o ambiente não consegue baixá-la.
- Piloto local com o projeto dbt de referência: 46 nós de recursos, 105 relações declaradas; 29 modelos comparados com o raw_code do manifest após normalização de BOM, CRLF e espaços externos. O mesmo input reproduziu o snapshot; roundtrip SQLite verificado.
- Prova de conceito de variantes com âncoras explícitas nas quatro expressões de contribuição: 63 nós e 150 arestas após enriquecimento local; 8 nós na projeção V1, 15 na V2, dois papéis modificados. O diff do snapshot físico consigo mesmo é vazio, enquanto o diff de variantes identifica alterações. Oito modelos consumidores potenciais no grafo de dependência declarado.
- Teste local de predicados CASE originais sobre 2.430 combinações controladas de flags/status/cancelamento: 13 divergências nesse domínio. Não implica frequência real nem admissibilidade de todas as combinações. Não houve execução do pipeline Snowflake, de expurgos, agregações ou congelamentos. A extração de operações do piloto foi ancorada e manualmente delimitada, não pelo adaptador SQLGlot.
- Dois HTMLs locais (DAG e comparação de variantes) foram gerados e testados no Chromium; seleção de visão e de nós funcionou sem erro de JavaScript. Nenhum SQL corporativo, manifest, ZIP, SQLite ou HTML com evidência privada foi publicado no GitHub.
- A comparação manifest/source exigiu normalização das quebras e espaços externos; o hash bruto do arquivo é preservado na evidência de correspondência.

Pendências impeditivas de RECONCILED: executar o adaptador SQLGlot com dependência disponível, completar extração e lineage de coluna (incluindo projeções wildcard, referências externas e macros), vínculo comprovado a Git, fallback estático, comparação de AST/cosmética e correspondência avançada, validação por regeneração e cobertura, testes de regressão do repositório inteiro e benchmark independente baseline vs grafo. A validação de comportamento histórico exige dados/engine autorizados e witnesses representativos. Nenhum gate foi implicitamente aprovado. Próxima etapa: completar implementação e executar os testes pendentes na mesma branch.


## Continuação da implementação — gates locais em 2026-12-12

O delta aprovado permanece intacto. Estado IN_PROGRESS; não há autorização de merge/reconciliação implícita.

| Etapa | Evidência | Resultado no escopo testado |
|---|---|---|
| Proveniência e regeneração | Commit 11236a7; 14 testes passaram, um pulado (SQLGlot). 32 fontes SQL do recorte vinculadas ao HEAD do projeto de referência com normalização exclusiva CRLF/LF; hashes preservados. 46 nós, 105 arestas, nenhum gap de mapa declarado detectado; regeneração e roundtrip SQLite idênticos. | PASS |
| Integridade e impacto | Commit 06d9781; 21 testes passaram, um pulado (SQLGlot). Projeção conferida contra snapshot persistido, corrupção de linhas/índices rejeitada, fronteiras não resolvidas e saídas do recorte explicitadas, diferenças de dependências separadas da expressão, filtro por tipo de aresta. Fluxo CLI validado. | PASS |
| Piloto de regressão | 63 nós, 150 arestas após âncoras manuais; 8/15 nós nas variantes, dois papéis modificados, 8 modelos potencialmente afetados, 13 divergências reproduzidas em 2.430 casos controlados. | PASS parcial, sem extração SQLGlot/engine |
| Interface | Chromium com HTML local carregado em memória: navegação de versões, diff, filtros, busca, seleção, evidências e expansão de cobertura; ambos os HTMLs sem erro JavaScript. Evidência e vizinhos por lado, dependências diferenciadas; união gráfica rotulada. | PASS no smoke test |
| Benchmark | docs/STRUCTURAL_GRAPH_BENCHMARK.md define controle A/B, referência independente, repetição, métricas e avaliação cega. | Protocolo documentado; execução PENDENTE |

Os três arquivos Python da segunda etapa e o renderizador foram conferidos por hash Git entre o conteúdo testado localmente e os blobs enviados. Os dados e HTMLs do piloto permanecem locais. A identificação Git comprova as fontes efetivamente conferidas, não a proveniência da geração do manifest ou do compilado. Não houve execução Snowflake.

Próximo gate no Work: instalar/pinar SQLGlot no ambiente isolado; executar todos os testes (inclusive o teste hoje pulado) e regressão integral do Semantic Git; automatizar a extração das operações e lineage, tratar wildcard/macros e fallback conservador, completar correspondência/normalização por AST, confrontar o piloto manual com extração independente e executar benchmark A/B. Não declarar RECONCILED enquanto faltarem os critérios de aceitação. Atualização incremental não foi incluída nesta rodada; eventual expansão material exige revisão do contrato.

## Reprodução independente — G0 e G1

- G0 verificou a branch em `aaec94c`, a main na base declarada `26cb4fd`, a aprovação em `7676f87` e a transição em `0cbb13c`. A comparação do arquivo aprovado mostrou somente metadados de estado/aprovação e evidências acrescentadas. A autorização de implementação foi reafirmada no handover.
- Baseline Python 3.12.14 em checkout dedicado: 21 de 22 testes de grafo e 62 de 63 testes totais aprovados, ambos com o mesmo skip por dependência ausente. `capabilities --json` executou e `validate --json` retornou PASS.
- G0 permanece em REVIEW para o corpus externo. O checkout e os diretórios de arquivos da sessão não continham `DBT_PROD.zip` ou seu manifest. A origem e os resultados do piloto permanecem evidência histórica.
- G1 passou com SQLGlot 28.10.1 instalado via uv em ambiente isolado. O adaptador anterior tratava o fallback do parser para comando opaco como extração parcial bem-sucedida. A regressão cobre comando opaco e erro de sintaxe em SQL com múltiplas instruções; ambos são diagnosticados e descartam o fragmento SQL inteiro. A suíte integral executou 64 testes, todos aprovados.
- G2 passou nas fixtures de operações, escopos, preservação de identificadores Snowflake entre aspas, wildcard simples, colunas renomeadas pelo CTE, ambiguidades e lineage entre modelos com dependência declarada. Atribuição usa localizadores da AST compilada. Wildcards externos, referências correlacionadas e resoluções dependentes de schema ou alias de cláusula continuam limitados. A suíte integral executou 67 testes aprovados.
- G3 entregou classificação cosmética de instruções por AST, observações de edição do SQLGlot e fallback estático com inventário, relações literais, fronteiras e regeneração. A suíte integral executou 69 testes aprovados. O gate permanece em REVIEW para correspondência avançada: movimentos de similaridade são candidatos e a cobertura de alinhamento e impacto por alteração ainda é parcial.
- G4 bloqueado pelo corpus. `DBT_PROD.zip` não foi encontrado nos arquivos locais da sessão nem na busca pelo nome no Drive conectado. A origem V1/V2, o grafo persistido real, os consumidores e os witnesses do indicador aguardam a fonte privada. O SQLite sintético foi salvo, recuperado e regenerado com igualdade exata.
- G5 passou no recorte sintético. Chromium com Playwright conferiu expansão do modelo, seleção Antes/Depois/Diff, painéis lado a lado no desktop, navegação upstream e viewport de 390 px. Zero exceções JavaScript e zero requisições HTTP. A apresentação de consequências reais segue vinculada ao G4.
- G6 permanece pendente. O protocolo requer casos e referência independente prévia, cinco pares independentes por caso e avaliação cega. Esta rodada não produziu métricas A/B.
- G7 executou 70 testes integrados aprovados e `validate --json` retornou PASS. `capabilities --json` executou com sucesso. A reconciliação permanece em REVIEW enquanto faltarem os critérios de comparação avançada, piloto real e benchmark independente. O contrato aprovado permanece intacto e o estado efetivo é IN_PROGRESS.
- Revisão de G3 e regressão final: comentários emitidos pelo parser ficam na evidência e fora da expressão normalizada. O diff apresenta caminhos potenciais de lineage para consumidores com expressão intacta, testados separadamente de diferenças estruturais diretas. A suíte atualizada executou 71 testes aprovados. Movimentos e alinhamentos que dependem de similaridade continuam sujeitos a revisão.

## Piloto automático com o corpus de referência

- G0 e G4 verificados no recorte do piloto. O arquivo localizado no Drive contém dois projetos, um deles com histórico Git e manifest v12. A fonte original confirma V1 e V2 coexistentes no mesmo SQL. O extractor 0.5.2 verificou 32 fontes contra Git, extraiu 29 recursos com SQL compilado, preservou três lacunas de SQL compilado e 14 recursos com evidência do manifest. O snapshot de 3.683 nós e 6.538 arestas reproduziu exatamente por regeneração e leitura SQLite.
- O primeiro build real revelou colisão de fontes anônimas na resolução de escopo Snowflake. A correção preserva separação de fontes e marca referências ambíguas como não resolvidas. As projeções automáticas têm 22 e 25 nós, oito e nove fronteiras não resolvidas e dois papéis modificados. O DAG declarado confirma oito consumidores potenciais. Os números do piloto manual correspondem a outro recorte.
- Witnesses executados localmente sobre expressões extraídas e transpiladas registraram 42 divergências em 5.832 combinações. Um subconjunto restrito a invariantes elementares da fonte registrou oito divergências em 972 entradas sintéticas. O relatório privado descreve população, cancelamento, status, expurgo, temporalidade, agregação e publicação. Validação de resultados históricos e da execução na engine original permanece pendente.
- G5 verificado no HTML real. Chromium confirmou expansão, V1/V2/Diff, evidências lado a lado, oito caminhos, sete exemplos e cobertura em desktop e largura de 390 px, sem exceções JavaScript e sem tráfego HTTP. SQLite, SQL, manifest, ZIP, JSON, HTML e relatório privados ficaram fora deste repositório.
- G6 bloqueado no preflight. O executor Codex de sessões independentes recebeu HTTP 401 ao inicializar o cliente com um prompt de disponibilidade sem fontes privadas. Nenhuma repetição A/B foi contabilizada. G7 registrou 72 testes aprovados e validação normativa PASS. A CHANGE segue IN_PROGRESS, com benchmark, refinamento de correspondência estrutural e verificação histórica em aberto.

## Revisão humana da apresentação

A inspeção móvel do piloto mostrou que a projeção em SVG e a lista plana dificultavam a compreensão. O HTML agora abre pelos papéis da variante, com síntese quando fornecida pelo piloto, e oferece inspeção de expressão e evidência por versão. A estrutura abre em grupos de modelos e operações, e os caminhos de impacto são agrupados pela primeira dependência downstream. Chromium verificou com o corpus real a troca de versão, comparação, evidências, expansão, busca, casos e rotas, sem erros JavaScript, tráfego HTTP ou rolagem horizontal a 390 px.

## Revisão do diff estrutural e novo preflight

O diff confirma movimentações de subárvores exatas e únicas detectadas pelo SQLGlot, mantém correspondências repetidas ou heurísticas como candidatas e distingue inserções que deslocam itens existentes. Fixtures verificaram os três casos e a saída determinística. A suíte integral executou 73 testes aprovados. No novo preflight de G6, a sessão independente falhou antes de responder: o serviço retornou HTTP 401 e o cliente informou que o token não pôde ser renovado e requer novo login. Nenhuma sessão A/B foi contabilizada. Estado IN_PROGRESS e merge bloqueado pela ausência das evidências obrigatórias do benchmark.

## Nova execução do benchmark após reautenticação

Login por dispositivo confirmado e sessão de disponibilidade respondida. Prepararam-se cinco casos, com fontes fornecidas nas duas condições e export estrutural adicional em B. Uma sessão independente produziu a referência separada, revisada contra as fontes antes das medições. O plano sorteou a ordem em cada par com seed 250512 e preservou hashes e eventos.

O executor retornou duas respostas utilizáveis em A. Dez chamadas atingiram 140 segundos, dez foram interrompidas quando o lote foi encerrado e 28 ainda não tinham iniciado. No diagnóstico posterior com uma sessão por vez, a primeira condição da fixture cosmética também atingiu 140 segundos sem resposta. O turno seguinte foi interrompido e os logs foram preservados. Não existe par completo para avaliação cega ou conclusão A/B. A compilação e persistência do snapshot real levaram 2,452 segundos no teste independente de custo.

O G6 permanece bloqueado pela ausência de respostas pareadas, agora após autenticação bem-sucedida. A suíte executou 73 testes aprovados e a validação normativa retornou PASS. O estado permanece IN_PROGRESS. Os artefatos e logs privados do benchmark ficam fora do Git.

## Resultado do benchmark controlado

G6 executado com 25 pares em cinco casos, 50 sessões efêmeras independentes e 50 respostas avaliadas às cegas com referência prévia. A rodada usou modelo fixo gpt-6.1-terra, esforço baixo, limite de 140 segundos e cliente app server compartilhado, mantendo threads independentes. A sessão mais lenta levou 8,498 segundos. Os diagnósticos anteriores ficaram fora da rodada. Uma primeira avaliação foi descartada, pois o avaliador não podia verificar citações à projeção. A avaliação refeita forneceu a mesma evidência estrutural para verificar qualquer resposta e manteve os grupos ocultos.

Diferença pareada mediana de recall (B menos A): EXEC_PROG +5 pontos percentuais, dependência indireta +20, cosmética −20, recorte 0 e referência externa −33. A precisão mediana foi igual nos cinco casos. O grupo B consumiu mais tokens de entrada nos cinco casos. O caso real registrou dois apontamentos críticos em A e quatro em B. Cinco foram omissões da ressalva sobre a projeção final ausente do recorte SQL. O sexto omitiu a alternativa de data de alteração nula. Não há evidência de ganho consistente para adoção geral. G7 manteve 73 testes aprovados e validação normativa PASS. O benchmark está concluído. A CHANGE permanece IN_PROGRESS para revisão humana do resultado e decisão sobre adoção, pois o protocolo prevê avaliação dos erros críticos antes do merge. Métricas detalhadas, respostas e fontes ficam no workspace privado.

## Correção e revalidação dos apontamentos críticos

O recorte do EXEC_PROG nas duas condições passou a incluir os localizadores da projeção final das quatro saídas V1/V2 e o FROM da view, mantendo a janela com a alternativa explícita de data de alteração nula. O braço estrutural passou a incluir os nós e evidências correspondentes da projeção e da expressão temporal. O SQL de negócio não foi alterado.

Uma nova rodada focalizada do EXEC_PROG completou cinco pares em até 11,021 segundos por sessão. As dez respostas trataram projeção final e data de alteração nula. A avaliação cega registrou zero apontamentos críticos em A e em B. As medianas A/B foram recall 0,45/0,50, precisão 1,00/1,00 e clareza 4,20/4,20. A rodada inicial foi preservada e os resultados dos outros quatro casos permanecem válidos para suas condições originais. A validação normativa PASS e a inspeção offline do HTML atualizado foram repetidas.

## Reconciliação e gate de merge

O responsável solicitou a incorporação na main após a entrega e a revalidação do caso crítico. O benchmark original e a revalidação permanecem registrados com os resultados mistos e os limites de cobertura. A revalidação resolveu os apontamentos críticos do recorte de aceitação. Os 73 testes passaram e a validação normativa retornou PASS. A seção Semantic Diff corresponde byte a byte à seção do commit aprovado. O delta físico introduz uma capacidade derivada do protocolo e não altera os documentos R/D/O. Os identificadores locais do diff permanecem como referências internas históricas, sem entidades R/D/O a promover. A main remota observada corresponde à base declarada.
