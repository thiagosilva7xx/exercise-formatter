# Árbitro LLM medido de ponta a ponta em train e val (7B.3)

Gerado por `experiments/medicao/relatorio_llm.py` a partir de `medir_llm.py`. Corpus sintético: **só train e val; o test e o test2 não são lidos aqui**. Dano = trocas que estragaram / trocas (um bloco que o parser tinha certo e o árbitro errou). Versões da confiança: `pre` (antes da gramática, produto das probabilidades dos tokens decisivos) e `renorm` (renormalizada sobre os candidatos). Critério de aceite: dano 0 em train e val, nenhum F1 menor, zero_perda com 0 defeitos.

**Regra do τ (só no val):** o ajuste com dano 0 no val, nenhum F1 menor que o sem LLM e mais correções; empate, o de maior limiar. Os reais e o test2 só aplicam o τ fixo.

**Repetição com o Q8_0:** só valeria se o Q4_K_M não tivesse dano 0 em **nenhum** limiar no val; ele tem dano 0 em todos os limiares da grade que fazem alguma troca, então não foi acionada (o Q8_0 só aparece na sanidade da cadeia: 19 de 20 contra 18 de 20).

**zero_perda com o LLM aplicado no τ escolhido** (`zero_perda.py --arbitro cache`): 0 defeitos (b) em val (40 PDFs), train (200) e nos 17 PDFs reais.

## LLM Qwen2.5-1.5B Q4_K_M

**τ escolhido no val:** versão `pre`, τ = 0.5

### train (T01 a T28; inflado para os modelos: o LLM e o TF-IDF treinaram neles)

| ajuste | F1 exerc. | F1 sol. | F1 seç. | consultas | trocas | corrigiram | estragaram | sem gabarito | dano |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sem LLM | 1.0000 | 1.0000 | 0.9589 | 0 | 0 | 0 | 0 | 0 | — |
| pre@0.5 | 0.9995 | 1.0000 | 0.9977 | 1146 | 19 | 18 | 1 | 0 | 0.053 |
| pre@0.7 | 1.0000 | 1.0000 | 1.0000 | 1146 | 18 | 18 | 0 | 0 | 0.000 |
| pre@0.8 | 1.0000 | 1.0000 | 1.0000 | 1146 | 18 | 18 | 0 | 0 | 0.000 |
| pre@0.9 | 1.0000 | 1.0000 | 0.9931 | 1146 | 15 | 15 | 0 | 0 | 0.000 |
| pre@0.95 | 1.0000 | 1.0000 | 0.9909 | 1146 | 14 | 14 | 0 | 0 | 0.000 |
| pre@0.98 | 1.0000 | 1.0000 | 0.9886 | 1146 | 13 | 13 | 0 | 0 | 0.000 |
| pre@0.99 | 1.0000 | 1.0000 | 0.9864 | 1146 | 12 | 12 | 0 | 0 | 0.000 |
| pre@0.995 | 1.0000 | 1.0000 | 0.9864 | 1146 | 12 | 12 | 0 | 0 | 0.000 |
| pre@0.999 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| renorm@0.5 | 0.9995 | 1.0000 | 0.9977 | 1146 | 19 | 18 | 1 | 0 | 0.053 |
| renorm@0.7 | 1.0000 | 1.0000 | 1.0000 | 1146 | 18 | 18 | 0 | 0 | 0.000 |
| renorm@0.8 | 1.0000 | 1.0000 | 1.0000 | 1146 | 18 | 18 | 0 | 0 | 0.000 |
| renorm@0.9 | 1.0000 | 1.0000 | 0.9954 | 1146 | 16 | 16 | 0 | 0 | 0.000 |
| renorm@0.95 | 1.0000 | 1.0000 | 0.9909 | 1146 | 14 | 14 | 0 | 0 | 0.000 |
| renorm@0.98 | 1.0000 | 1.0000 | 0.9886 | 1146 | 13 | 13 | 0 | 0 | 0.000 |
| renorm@0.99 | 1.0000 | 1.0000 | 0.9864 | 1146 | 12 | 12 | 0 | 0 | 0.000 |
| renorm@0.995 | 1.0000 | 1.0000 | 0.9864 | 1146 | 12 | 12 | 0 | 0 | 0.000 |
| renorm@0.999 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |

- Documentos: 200; com consulta ao LLM: 200 (1146 consultas, 5.7 por documento com consulta, máximo 12).
- Tempo do LLM por documento **sem a subida do servidor** (só as perguntas): média 7.3 s, mediana 6.3 s, p95 13.9 s, máximo 48.0 s (por consulta: 1.27 s).
- Tempo total por documento (ler o PDF + parser + LLM, sem a subida): média 7.3 s, mediana 6.3 s.
- Subida do servidor: 10.3 s (paga uma vez, na 1ª consulta).

### val (T29 a T34; independente do treino do LLM, mas saturado: um TF-IDF de caracteres faz 100% nos papéis)

| ajuste | F1 exerc. | F1 sol. | F1 seç. | consultas | trocas | corrigiram | estragaram | sem gabarito | dano |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sem LLM | 1.0000 | 1.0000 | 0.9067 | 0 | 0 | 0 | 0 | 0 | — |
| pre@0.5 | 1.0000 | 1.0000 | 1.0000 | 255 | 7 | 7 | 0 | 0 | 0.000 |
| pre@0.7 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| pre@0.8 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| pre@0.9 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| pre@0.95 | 1.0000 | 1.0000 | 0.9315 | 255 | 2 | 2 | 0 | 0 | 0.000 |
| pre@0.98 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| pre@0.99 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| pre@0.995 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| pre@0.999 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| renorm@0.5 | 1.0000 | 1.0000 | 1.0000 | 255 | 7 | 7 | 0 | 0 | 0.000 |
| renorm@0.7 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| renorm@0.8 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| renorm@0.9 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| renorm@0.95 | 1.0000 | 1.0000 | 0.9315 | 255 | 2 | 2 | 0 | 0 | 0.000 |
| renorm@0.98 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| renorm@0.99 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| renorm@0.995 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| renorm@0.999 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |

- Documentos: 40; com consulta ao LLM: 40 (255 consultas, 6.4 por documento com consulta, máximo 13).
- Tempo do LLM por documento **sem a subida do servidor** (só as perguntas): média 7.8 s, mediana 5.8 s, p95 15.1 s, máximo 20.5 s (por consulta: 1.23 s).
- Tempo total por documento (ler o PDF + parser + LLM, sem a subida): média 7.9 s, mediana 5.9 s.
- **Subida do servidor: 10.3 s**, paga **uma vez**, na 1ª consulta do processo (o servidor não sobe antes: conferido no harness e em teste). O 1º documento com consulta levaria 23.9 s de LLM com a subida, contra 13.5 s sem ela.
## TF-IDF (referência)

**τ escolhido no val:** versão `pre`, τ = 0.5

### train (T01 a T28; inflado para os modelos: o LLM e o TF-IDF treinaram neles)

| ajuste | F1 exerc. | F1 sol. | F1 seç. | consultas | trocas | corrigiram | estragaram | sem gabarito | dano |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sem LLM | 1.0000 | 1.0000 | 0.9589 | 0 | 0 | 0 | 0 | 0 | — |
| pre@0.5 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| pre@0.7 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| pre@0.8 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| pre@0.9 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| pre@0.95 | 1.0000 | 1.0000 | 0.9819 | 1146 | 10 | 10 | 0 | 0 | 0.000 |
| pre@0.98 | 1.0000 | 1.0000 | 0.9655 | 1146 | 3 | 3 | 0 | 0 | 0.000 |
| pre@0.99 | 1.0000 | 1.0000 | 0.9655 | 1146 | 3 | 3 | 0 | 0 | 0.000 |
| pre@0.995 | 1.0000 | 1.0000 | 0.9589 | 1146 | 0 | 0 | 0 | 0 | — |
| pre@0.999 | 1.0000 | 1.0000 | 0.9589 | 1146 | 0 | 0 | 0 | 0 | — |
| renorm@0.5 | 1.0000 | 1.0000 | 0.9864 | 1146 | 12 | 12 | 0 | 0 | 0.000 |
| renorm@0.7 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| renorm@0.8 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| renorm@0.9 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| renorm@0.95 | 1.0000 | 1.0000 | 0.9841 | 1146 | 11 | 11 | 0 | 0 | 0.000 |
| renorm@0.98 | 1.0000 | 1.0000 | 0.9819 | 1146 | 10 | 10 | 0 | 0 | 0.000 |
| renorm@0.99 | 1.0000 | 1.0000 | 0.9679 | 1146 | 4 | 4 | 0 | 0 | 0.000 |
| renorm@0.995 | 1.0000 | 1.0000 | 0.9655 | 1146 | 3 | 3 | 0 | 0 | 0.000 |
| renorm@0.999 | 1.0000 | 1.0000 | 0.9589 | 1146 | 0 | 0 | 0 | 0 | — |

- Documentos: 200; com consulta ao LLM: 200 (1146 consultas, 5.7 por documento com consulta, máximo 12).
- Tempo do LLM por documento **sem a subida do servidor** (só as perguntas): média 0.0 s, mediana 0.0 s, p95 0.0 s, máximo 0.1 s (por consulta: 0.00 s).
- Tempo total por documento (ler o PDF + parser + LLM, sem a subida): média 0.1 s, mediana 0.1 s.

### val (T29 a T34; independente do treino do LLM, mas saturado: um TF-IDF de caracteres faz 100% nos papéis)

| ajuste | F1 exerc. | F1 sol. | F1 seç. | consultas | trocas | corrigiram | estragaram | sem gabarito | dano |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sem LLM | 1.0000 | 1.0000 | 0.9067 | 0 | 0 | 0 | 0 | 0 | — |
| pre@0.5 | 1.0000 | 1.0000 | 1.0000 | 255 | 7 | 7 | 0 | 0 | 0.000 |
| pre@0.7 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| pre@0.8 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| pre@0.9 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| pre@0.95 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| pre@0.98 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| pre@0.99 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| pre@0.995 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| pre@0.999 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| renorm@0.5 | 1.0000 | 1.0000 | 1.0000 | 255 | 7 | 7 | 0 | 0 | 0.000 |
| renorm@0.7 | 1.0000 | 1.0000 | 0.9714 | 255 | 5 | 5 | 0 | 0 | 0.000 |
| renorm@0.8 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| renorm@0.9 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| renorm@0.95 | 1.0000 | 1.0000 | 0.9444 | 255 | 3 | 3 | 0 | 0 | 0.000 |
| renorm@0.98 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| renorm@0.99 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| renorm@0.995 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |
| renorm@0.999 | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |

- Documentos: 40; com consulta ao LLM: 40 (255 consultas, 6.4 por documento com consulta, máximo 13).
- Tempo do LLM por documento **sem a subida do servidor** (só as perguntas): média 0.0 s, mediana 0.0 s, p95 0.0 s, máximo 0.1 s (por consulta: 0.00 s).
- Tempo total por documento (ler o PDF + parser + LLM, sem a subida): média 0.1 s, mediana 0.1 s.
