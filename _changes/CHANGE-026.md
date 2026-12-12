change: CHANGE-026
status: RECONCILED
approved_semantic_commit: 1768aa041b7fc8e22bd996f82c44b1debd832269
approval_scope:
  - _changes/CHANGE-026.md
base_commit: 73facacc2dd4ff848507e2899bfb76aacc616f55
reason: Ajudar leitores de fora do domínio a entender e aplicar regras descritas em português técnico, preservando identidade e rastreabilidade.
namespace: root
branch: change/root/CHANGE-026-pt-br-utf8

# CHANGE-026 - Redação técnica em português do Brasil e UTF-8

## Intenção

Tornar o texto do Semantic Git compreensível para quem ainda não conhece o domínio. A regra deve dizer, em frases diretas, o que acontece, quando acontece e quais condições alteram o resultado.

A proposta é uma convenção de redação em português do Brasil. Aproveita princípios de linguagem técnica controlada associados ao ASD-STE100, como consistência de vocabulário e frases simples. A adaptação tem regras próprias e não declara conformidade com o padrão inglês.

## Semantic Diff

### REQUIREMENTS

**ADD**

- **R-A** - Redigir em português do Brasil o texto autoral novo ou revisado, neste repositório, destinado a orientar a leitura humana de R/D/O, CHANGEs e explicações de resultados. Preservar os literais, identificadores e citações que o leitor precisa localizar na fonte.
- **R-B** - Fazer com que cada regra possa ser entendida e aplicada sem depender de vocabulário implícito, de regras anteriores ou da implementação física como única explicação.
- **R-C** - Preservar caracteres do português do Brasil e textos técnicos no fluxo da fonte até a publicação humana. Usar UTF-8 nos arquivos textuais canônicos e em seus derivados textuais.

### DECISIONS

**ADD**

- **D-A** - Organizar o texto em frases diretas com uma ideia principal por frase. Identificar a ocorrência ou medida antes de introduzir seus códigos. Separar condição, consequência e exceção quando sua combinação dificultar a leitura. Atende R-A e R-B.
- **D-B** - Usar um termo estável por conceito. Definir na primeira ocorrência as siglas e os termos de domínio de que o leitor precisa para aplicar a regra. Quando a definição não tiver evidência, preservar o nome ou código da fonte e explicitar somente seu efeito comprovado. Atende R-A e R-B.
- **D-C** - Escrever regras paralelas com o mesmo vocabulário e as condições completas de cada caso. Quando duas classificações puderem coexistir, declarar isso se for necessário à aplicação da regra. Cada item deve resolver uma entidade semântica; as referências explícitas continuam disponíveis para rastreabilidade. Atende R-B.
- **D-D** - Preservar o contrato documental da seção 23.3, os títulos e as palavras reservadas do protocolo, os IDs, os vínculos, as fontes citadas e os layouts de publicação. Aplicar o padrão prospectivamente, sem reescrever documentos arquivados nem alterar significado sob o pretexto de simplificar a redação. Atende R-A a R-C.
- **D-E** - Separar a verificação objetiva de codificação e estrutura da revisão humana de compreensão. Preservar a compatibilidade atual de leitura com BOM UTF-8. A revisão deve conferir equivalência semântica, suficiência de contexto e aplicação da regra a um exemplo. Atende R-B e R-C.

### OPERATIONS

**ADD**

- **O-A** - Registrar a convenção em SEMANTIC_GIT.md e orientar sua aplicação em AGENTS.md. Usar exemplos sintéticos para demonstrar a leitura de condições, recortes e exceções. Atende D-A a D-D.
- **O-B** - Reusar a validação canônica de codificação e estrutura. Cobrir em testes a rejeição de bytes inválidos e a preservação de acentos, cedilha e identificadores na passagem da fonte validada para a publicação. Usar o publicador oficial para verificar o PDF. Atende D-D e D-E.
- **O-C** - Revisar um caso controlado de classificação por tipo de serviço. Verificar se um leitor consegue identificar a ocorrência, dizer quais grupos a incluem e reconhecer a sobreposição. Registrar a evidência de revisão antes da reconciliação. Usar o caso real do EXEC_PROG somente no ambiente privado já destinado ao piloto. Atende D-A a D-E.

## Critérios de aceitação

- Texto novo em PT-BR preserva grafia, siglas e literais da fonte. O validador aceita o contrato UTF-8 existente e sinaliza entrada inválida com evidência testável.
- O antes e o depois de um exemplo sintético permitem conferir equivalência das condições. Um leitor pode aplicar cada regra ao exemplo sem remontar listas por referência a itens anteriores.
- O corpo R/D/O mantém a lista direta de itens. A publicação continua derivada pela CLI oficial. A leitura de acentos e de identificadores é conferida no Markdown e no PDF.
- Nenhum arquivo ou dado do piloto privado entra nesta mudança. A correção de um R/D/O de aplicação existente segue a governança desse namespace.

## Evidência do preflight

Controlador root. A base é a main local indicada em base_commit. A identidade estava livre no namespace, no histórico recuperável e nas referências Git verificadas. A CHANGE-018 já disciplina o resumo humano de uma CHANGE. A CHANGE-015 disciplina a apresentação visual do PDF. O validador existente já lê os documentos usando UTF-8 com tolerância a BOM. O trabalho proposto aproveita essas capacidades.

Estado DRAFT. A solicitação autoriza preparar a proposta. A próxima etapa dependente de autorização é implementar o Semantic Diff aprovado em SEMANTIC_GIT.md, AGENTS.md e nos testes pertinentes.

## Aprovação

O responsável aprovou e autorizou explicitamente a implementação de root:CHANGE-026 no commit 1768aa0.

## Evidências de implementação

A seção 23.4 de SEMANTIC_GIT.md define a convenção, e AGENTS.md orienta os agentes e apresenta um caso sintético. O exemplo preserva as mesmas condições antes e depois. A conferência incluiu inspeção, reparo, teste e um serviço fora dos dois recortes. A revisão humana de compreensão do exemplo fica pendente até haver resposta de um leitor.

Os testes passam pela validação canônica e pelo publicador oficial. Verificam bytes inválidos, leitura com BOM UTF-8, conteúdo em português no Markdown e no PDF e preservação do identificador R-001. A suíte executou 76 testes aprovados, sem skips, com SQLGlot 28.10.1, ReportLab 4.4.9 e pdftotext. A validação do repositório retornou PASS.

O Semantic Diff aprovado permanece intacto. O trabalho ficou restrito à especificação, às instruções operacionais, aos testes de publicação e a esta CHANGE. O exemplo é sintético. Estado IN_PROGRESS até concluir a revisão humana de leitura.

## Reconciliação

O responsável aprovou a revisão de leitura apresentada no fechamento da implementação. O aceite foi registrado como revisão humana qualitativa, sem atribuir ao leitor uma resposta individual ao exercício. A equivalência das duas redações foi conferida para os quatro casos sintéticos documentados.

O contrato aprovado em 1768aa0 permanece intacto. A suíte integral confirmou 76 testes aprovados. A validação estrutural retornou PASS. A convenção é uma alteração de protocolo e não introduz entidades R/D/O em namespaces de negócio. Estado RECONCILED.
