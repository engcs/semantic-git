# Benchmark de compreensão — CHANGE-025

Protocolo experimental proposto para execução no Work. Não constitui nova regra normativa, resultado medido nem aprovação de reconciliação.

## Hipótese e controle

Verificar se a representação estrutural persistente melhora a compreensão **fundamentada** da mudança de comportamento, não apenas a fluência da resposta. Comparar duas condições em sessões novas e independentes: A = Semantic Git/skills existentes e acesso às fontes; B = mesmos recursos mais grafo e suas consultas. Congelar versão do modelo, esforço, prompt, fontes, escopo, ferramentas, limite de tokens e tempo. Não fornecer à condição B resumos com a resposta pronta. O custo de construção do grafo deve ser reportado separadamente e amortizado por número de consultas.

## Casos e referência independente

Antes da execução, um revisor independente delimita as variantes por papel e fonte e registra, em arquivo privado, os fatos de referência, seus identificadores, criticidade, evidência física e classificação: comprovado, hipótese ou não determinável. Separar referência de avaliação dos materiais fornecidos aos agentes. Não usar a saída do piloto como gabarito sem conferência independente.

Casos mínimos: diferença material V1/V2 com DAG de modelos idêntico; dependência indireta alterada com expressão consumidora intacta; alteração cosmética sem efeito; recurso presente fora de escopo; referência externa não resolvida. Incluir casos negativos para medir falsos positivos. Selecionar witnesses controlados e casos de fronteira; resultados históricos só podem ser avaliados com dados e engine autorizados. Não publicar fontes, manifests, SQLite ou evidência privada.

## Execução

Para cada caso, realizar cinco pares A/B em sessões independentes, em ordem aleatorizada com seed registrado. Fixar perguntas equivalentes: o que mudou, sob quais condições, quais consumidores podem ser afetados, quais evidências sustentam cada afirmação e o que não se pode concluir. Registrar identificador do caso e repetição, versão e parâmetros, hashes das fontes, duração, tokens se disponíveis, comandos executados, cobertura, resposta bruta e falhas. Não substituir repetições malsucedidas silenciosamente. Se o extrator não cobrir um caso, relatar a lacuna e não completar o grafo com a resposta esperada.

## Avaliação

Revisores cegos à condição avaliam respostas embaralhadas, com identificadores neutros. Separar afirmações materiais atômicas e verificar cada evidência na fonte. Medir:

| Métrica | Definição |
|---|---|
| Recall fundamentado | Fatos de referência corretamente recuperados com evidência / fatos de referência aplicáveis |
| Precisão fundamentada | Afirmações materiais corretas e sustentadas / afirmações materiais feitas |
| Erros críticos | Contagem de conclusões materiais incorretas, ou ausência de ressalva obrigatória quando a evidência é insuficiente |
| Afirmações sem suporte | Contagem e proporção de alegações não verificáveis |
| Clareza | Escala 1–5: distinção antes/depois, causalidade, condições, evidência, limites; cada dimensão pontuada separadamente |
| Eficiência | Duração e tokens observados por execução; custo de construção separado |

Denominadores vazios são N/A, não 100%. Apresentar métricas por caso e condição, diferenças pareadas, distribuição e discordâncias entre revisores. Não confundir potencial impacto estrutural com mudança observada de resultado. Não imputar tokens ou tempos indisponíveis. Documentar critérios antes de revelar resultados.

## Gate

Protocolo e casos revisados antes de medir; execução independente completa; nenhuma regressão crítica aceita automaticamente. Atribuir ganho ao grafo somente quando os resultados sustentarem a conclusão, com ressalvas para variação e tamanho amostral. O responsável humano decide se a melhoria justifica adoção. Gate permanece pendente até execução e revisão; 2.430 combinações de predicados do piloto são teste comportamental local, não benchmark A/B.
