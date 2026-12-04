# O LLM e o TF-IDF nos casos reais rotulados (7B.4)

Gerado por `experiments/medicao/analisar_reais_llm.py`. Árbitro: `q4`, confiança `pre`, **τ = 0.5 escolhido no val** (`llm_medicao.md`) e só aplicado aqui. Casos: 199 decididos da folha de rotulagem (gold revisado pelo autor em 14/11/2026: o rótulo final é o dele nos 49 casos que ele revisou e que seguem decididos e o do assistente de IA nos outros) e 6 da etapa 6. Certo = o grupo do rótulo (exercício, solução, seção, ou não abre nada) coincide com o do rótulo humano. Entre colchetes, o intervalo de Wilson de 95%.

**Poucas divergências:** dos 199 casos da folha, o parser diverge do rótulo humano em 12 no grupo (18 no rótulo exato: preambulo e continuacao são do mesmo grupo); correções e danos são contagens pequenas, e nada aqui autoriza concluir além delas.

## Por ponto de decisão (199 casos da folha)

| grupo | casos | NullArbiter (o parser) | LLM τ=0.5 (pre): acerto | LLM τ=0.5 (pre): corrigiu / estragou | LLM sem limiar: acerto | LLM sem limiar: corrigiu / estragou | TF-IDF τ=0.5 (pre): acerto | TF-IDF τ=0.5 (pre): corrigiu / estragou | TF-IDF sem limiar: acerto | TF-IDF sem limiar: corrigiu / estragou |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| exercicio | 87 | 87/87 = 100% [96–100] | 63/87 = 72% [62–81] | 0 / 24 (24 trocas) | 61/87 = 70% [60–79] | 0 / 26 (26 trocas) | 86/87 = 99% [94–100] | 0 / 1 (1 trocas) | 27/87 = 31% [22–41] | 0 / 60 (60 trocas) |
| solucao | 30 | 30/30 = 100% [89–100] | 24/30 = 80% [63–90] | 0 / 6 (6 trocas) | 24/30 = 80% [63–90] | 0 / 6 (6 trocas) | 30/30 = 100% [89–100] | 0 / 0 (0 trocas) | 28/30 = 93% [79–98] | 0 / 2 (2 trocas) |
| secao | 52 | 52/52 = 100% [93–100] | 38/52 = 73% [60–83] | 0 / 14 (14 trocas) | 38/52 = 73% [60–83] | 0 / 14 (14 trocas) | 49/52 = 94% [84–98] | 0 / 3 (3 trocas) | 12/52 = 23% [14–36] | 0 / 40 (40 trocas) |
| titulo_recusado | 30 | 18/30 = 60% [42–75] | 17/30 = 57% [39–73] | 4 / 5 (10 trocas) | 18/30 = 60% [42–75] | 5 / 5 (11 trocas) | 18/30 = 60% [42–75] | 0 / 0 (0 trocas) | 19/30 = 63% [46–78] | 1 / 0 (1 trocas) |
| **todos** | 199 | 187/199 = 94% [90–97] | 142/199 = 71% [65–77] | 4 / 49 (54 trocas) | 141/199 = 71% [64–77] | 5 / 51 (57 trocas) | 183/199 = 92% [87–95] | 0 / 4 (4 trocas) | 86/199 = 43% [37–50] | 1 / 102 (103 trocas) |

## Por faixa de confiança do parser (199 casos da folha)

| grupo | casos | NullArbiter (o parser) | LLM τ=0.5 (pre): acerto | LLM τ=0.5 (pre): corrigiu / estragou | LLM sem limiar: acerto | LLM sem limiar: corrigiu / estragou | TF-IDF τ=0.5 (pre): acerto | TF-IDF τ=0.5 (pre): corrigiu / estragou | TF-IDF sem limiar: acerto | TF-IDF sem limiar: corrigiu / estragou |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| alta (os 50 decididos do erro confiante) | 50 | 50/50 = 100% [93–100] | 34/50 = 68% [54–79] | 0 / 16 (16 trocas) | 33/50 = 66% [52–78] | 0 / 17 (17 trocas) | 49/50 = 98% [90–100] | 0 / 1 (1 trocas) | 20/50 = 40% [28–54] | 0 / 30 (30 trocas) |
| média | 89 | 89/89 = 100% [96–100] | 66/89 = 74% [64–82] | 0 / 23 (23 trocas) | 65/89 = 73% [63–81] | 0 / 24 (24 trocas) | 86/89 = 97% [91–99] | 0 / 3 (3 trocas) | 32/89 = 36% [27–46] | 0 / 57 (57 trocas) |
| baixa | 60 | 48/60 = 80% [68–88] | 42/60 = 70% [57–80] | 4 / 10 (15 trocas) | 43/60 = 72% [59–81] | 5 / 10 (16 trocas) | 48/60 = 80% [68–88] | 0 / 0 (0 trocas) | 34/60 = 57% [44–68] | 1 / 15 (16 trocas) |

**Erro confiante** (blocos de confiança alta, que o programa **não** consultaria): o parser erra 0/50 = 0% [0–7] dos 50 casos de confiança alta. Aqui o LLM foi perguntado neles só para medir.


## Calibração do LLM nos reais (descritiva; não escolhe nada)

Os 57 casos da folha em que o LLM quer mudar o rótulo (com efeito), por confiança (`pre`): quantos o humano confirma (o grupo do LLM é o do humano) e quantos contradiz (o do parser é o do humano).

| confiança do LLM | quer mudar | humano confirma o LLM | humano contradiz o LLM (o parser estava certo) | nenhum dos dois |
| --- | --- | --- | --- | --- |
| < 0,5 | 3 | 1 | 2 | 0 |
| 0,5 a 0,9 | 30 | 1 | 28 | 1 |
| 0,9 a 0,99 | 17 | 0 | 17 | 0 |
| >= 0,99 | 7 | 3 | 4 | 0 |

Onde o LLM contradiz um parser que estava certo (ponto, rótulo do parser, rótulo do LLM): 19× ('exercicio', 'exercicio', 'continuacao'); 14× ('secao', 'secao', 'continuacao'); 7× ('exercicio', 'exercicio', 'passo_de_teoria'); 6× ('solucao', 'solucao', 'continuacao'); 4× ('titulo_recusado', 'continuacao', 'secao'); 1× ('titulo_recusado', 'preambulo', 'secao').


## Eixo de estrutura (7.3): todos os exercícios rotulados

Exercícios e soluções rotulados: 117 da folha (0 errados do parser) e os 5 passos de teoria da Isomeria (etapa 6, errados). `estrutura` conta os sinais `numeracao`, `estilo_minoritario`, `sem_alternativas` e `texto_de_instrucao` (`experiments/arbitro_llm/structure_axis.py`). **Só medição**: o critério de consulta não mudou.

### Exercícios (92)

| estrutura | certos | errados | sinais (nos certos / nos errados) |
| --- | --- | --- | --- |
| alta | 79 | 0 | - / - |
| media | 8 | 0 | {'sem_alternativas': 8} / - |
| baixa | 0 | 5 | - / {'estilo_minoritario': 5, 'sem_alternativas': 5, 'texto_de_instrucao': 2} |

- **Custo de consulta** se o eixo mandasse consultar: 8/87 = 9% [5–17] dos certos cairiam em estrutura média ou baixa (consultas sem necessidade).
- **Erro confiante**: 0 de 5 errados ficam em estrutura alta (não seriam consultados).

### Soluções (30)

| estrutura | certos | errados | sinais (nos certos / nos errados) |
| --- | --- | --- | --- |
| alta | 30 | 0 | - / - |
| media | 0 | 0 | - / - |
| baixa | 0 | 0 | - / - |

- **Custo de consulta** se o eixo mandasse consultar: 0/30 = 0% [0–11] dos certos cairiam em estrutura média ou baixa (consultas sem necessidade).
- Nenhum exercício errado entre os rotulados.

## Guarda dos 17 PDFs com o LLM ligado no τ fixo

| PDF | consultas (programa) | trocas | sem LLM | com LLM | esperado (gold_real) |
| --- | --- | --- | --- | --- | --- |
| 2024_SISTEMATICA2_6oANO_prova.pdf.pdf | 43 | 11 | 55/0/9 | 44/0/9 | — |
| 2024_SISTEMATICA2_7oANO_prova.pdf.pdf | 43 | 10 | 55/0/8 | 46/0/9 | 55/0/9 |
| C5 - TEORIA.pdf | 8 | 0 | 0/0/7 | 0/0/7 | 0/0/7 |
| C5E1.pdf | 30 | 0 | 29/0/0 | 29/0/0 | — |
| C5E2.pdf | 32 | 3 | 34/0/0 | 31/0/0 | — |
| C6E1.pdf | 50 | 4 | 49/0/0 | 45/0/0 | — |
| C6E2.pdf | 41 | 1 | 42/0/0 | 41/0/0 | — |
| Geometria Analitica - Ponto e Reta 3a serie.pd | 107 | 21 | 49/49/8 | 48/40/4 | 49/49/8 |
| Geometria Euclidiana - Posicao Diedros e Plano | 70 | 8 | 35/35/6 | 33/32/6 | 35/35/6 |
| Isomeria Geometrica e Optica - Guia Rapido.pdf | 35 | 17 | 15/10/11 | 12/0/12 | 10/10/ |
| MHS Pendulo e Massa-Mola - Lista de Exercicios | 13 | 1 | 16/0/0 | 15/0/0 | 16/0/ |
| Matematica Basica - Lista de Exercicios (do co | 93 | 26 | 49/49/9 | 9/43/2 | 49/49/9 |
| Simulado_ENEM_Mat_3serie.pdf | 7 | 0 | 15/0/0 | 15/0/0 | 15/0/ |
| aquecimento-física-Fenômenos Ondulatórios-25-1 | 11 | 5 | 15/0/2 | 12/0/4 | 15/0/ |
| edital-no-019-2023-resultado-final-do-concurso | 120 | 0 | 0/0/0 | 0/0/0 | 0/0/ |
| lista_questoes_selecionadas_24-09-2026_19h20.p | 48 | 20 | 27/27/0 | 27/7/20 | 27/27/ |

Contagens (exercícios/soluções/seções sem auxiliares) iguais com e sem LLM em 4 de 16 PDFs.

### Tempo por documento nos reais (as perguntas do programa mais as dos casos rotulados; sem a subida)

- Tempo do LLM por documento: média 54 s, mediana 44 s, p95 106 s, máximo 127 s (Geometria Analitica - Ponto e ); 804 consultas em 16 documentos, das quais 751 são as que o programa faria (teto de 120 por documento).
- O teto de 120 corta o edital (1.684 candidatos, só 120 perguntados); sem o teto o tempo dele seria cerca de 14 vezes maior.
- Subida do servidor: **19.4 s**, paga uma vez, na 1ª consulta. O 1º documento com consulta (2024_SISTEMATICA2_6oANO_prova.) levou 63 s de LLM com a subida e 44 s sem ela.

