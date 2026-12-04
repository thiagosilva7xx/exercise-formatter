# Concordância entre o assistente e o autor

Gerado por `experiments/medicao/concordancia_gold.py`. O autor (Thiago) revisou, de forma independente, **50** dos 200 casos da folha de rotulagem (semente 20261108): as 14 divergências entre o parser e o assistente, os 6 casos que o assistente deixou `nao_sei` e 30 sorteados (semente 20261114) entre os que concordavam. O rótulo do autor usado aqui é **o da coluna dele**, antes dos dois ajustes que ele deu por escrito (os 5 "QUESTÃO n" e o R098); os rótulos são só de avaliação.

## (a) Nos 30 sorteados (casos em que o parser e o assistente concordavam)

| versão | n | acordos | proporção | Wilson 95% | kappa de Cohen |
| --- | --- | --- | --- | --- | --- |
| todos os 30 (o `nao_sei` do R004 conta como desacordo) | 30 | 26 | 87% | 70–95% | 0.80 |
| sem o R004 (o autor não soube rotular) | 29 | 26 | 90% | 74–96% | 0.84 |

Referência calculada fora: 26 de 30 (87%), kappa ≈ 0,80: **confere**

O intervalo é largo (n = 30): a concordância verdadeira pode estar entre cerca de 70% e 95%. **Atenção ao viés de seleção:** estes 30 foram sorteados entre os casos em que o parser **e** o assistente já concordavam; a concordância assistente × autor aqui não vale para os 150 casos que o autor não revisou nem para os casos duvidosos (esses estão nas 14 divergências abaixo).

## (b) Nas 14 divergências entre o parser e o assistente

O autor deu razão **ao assistente em 7**, **ao parser em 3** e **a nenhum dos dois em 4**.

| caso | autor | assistente | parser | quem tinha razão |
| --- | --- | --- | --- | --- |
| R144 | secao | secao | preambulo | assistente |
| R098 | exercicio | secao | preambulo | nenhum |
| R112 | secao | secao | preambulo | assistente |
| R176 | secao | continuacao | preambulo | nenhum |
| R025 | secao | secao | preambulo | assistente |
| R199 | secao | secao | preambulo | assistente |
| R118 | preambulo | continuacao | preambulo | parser |
| R017 | preambulo | continuacao | preambulo | parser |
| R180 | secao | secao | preambulo | assistente |
| R177 | continuacao | secao | preambulo | nenhum |
| R147 | secao | titulo_do_documento | secao | parser |
| R138 | secao | continuacao | preambulo | nenhum |
| R009 | continuacao | continuacao | preambulo | assistente |
| R079 | secao | secao | preambulo | assistente |

## (c) Nos 6 casos que o assistente deixou `nao_sei`

| caso | texto (40 caracteres) | o autor rotulou | valor final (com o ajuste) | vale no ponto? |
| --- | --- | --- | --- | --- |
| R003 | 8 · Problemas | secao | secao | sim |
| R041 | (omitido) | secao | preambulo | sim |
| R197 | (omitido) | secao | preambulo | sim |
| R072 | (omitido) | secao | preambulo | sim |
| R168 | (omitido) | secao | preambulo | sim |
| R087 | (omitido) | secao | preambulo | sim |

Cinco são "QUESTÃO n" (ponto `titulo_recusado`): a coluna do autor diz `secao`, mas por escrito ele disse que funcionam como preâmbulo do exercício, e vale `preambulo`. O sexto ("8 · Problemas", ponto `secao`) é `secao`. Nenhum ficou como `nao_sei`; o único `nao_sei` do autor é o R004 (o bloco "O" da capa, sorteado), que sai da avaliação.

## (d) As discordâncias entre o autor e o assistente

Nos 44 casos em que o assistente deu rótulo (30 sorteados e 14 divergentes), o autor discordou do assistente em **11** (os 6 `nao_sei` do assistente estão em (c)).

| caso | ponto | autor | assistente | parser | texto (40 caracteres) |
| --- | --- | --- | --- | --- | --- |
| R091 | titulo_recusado | secao | preambulo | preambulo | (omitido) |
| R004 | titulo_recusado | nao_sei | preambulo | preambulo | O |
| R039 | titulo_recusado | secao | preambulo | preambulo | Geometria euclidiana |
| R191 | secao | preambulo | secao | secao | (omitido) |
| R098 | titulo_recusado | exercicio | secao | preambulo | 1 Ponto de partida: o que é isomeria? |
| R176 | titulo_recusado | secao | continuacao | preambulo | (omitido) |
| R118 | titulo_recusado | preambulo | continuacao | preambulo | (omitido) |
| R017 | titulo_recusado | preambulo | continuacao | preambulo | (omitido) |
| R177 | titulo_recusado | continuacao | secao | preambulo | Propriedades: cis e trans são substância |
| R147 | secao | secao | titulo_do_documento | secao | LISTA DE EXERCÍCIOS |
| R138 | titulo_recusado | secao | continuacao | preambulo | (omitido) |

**Onde se concentram:** 9 das 11 discordâncias são **fronteira entre seção, preâmbulo, continuação e título do documento**, em blocos com cara de título (ponto `secao` ou `titulo_recusado`); por ponto: titulo_recusado 9, secao 2. Pares (autor × assistente): preambulo × secao: 3; continuacao × secao: 3; continuacao × preambulo: 2; nao_sei × preambulo: 1; exercicio × secao: 1; secao × titulo_do_documento: 1.

O que sobra fora dessa fronteira: R004 (autor nao_sei, assistente preambulo), R098 (autor exercicio, assistente secao). Nenhuma discordância é entre `exercicio`, `passo_de_teoria` e `solucao` sobre um exercício de verdade, exceto o R098 (autor `exercicio` num ponto em que ele não vale: ver `docs/gold_blocos_reais.md`).

**Leitura:** o assistente erra, quando erra, onde a fronteira é de convenção: o que é título de seção, de documento ou só cabeçalho. As convenções do autor estão em `docs/gold_blocos_reais.md`. O caso R191 ("Matemática – Questões de 11 a 20", `preambulo` na revisão independente) contradizia o gabarito de seções dos reais, que conta esses cabeçalhos como seção; o autor o corrigiu para `secao` depois da revisão (seção (e)).

## (e) Depois das duas correções do autor depois da revisão

As seções (a) a (d) usam a coluna da revisão **independente** (o autor não tinha visto o rótulo do assistente nem o do parser) e não mudam. Depois dela, em 14/11/2026, o autor corrigiu dois rótulos, já sabendo da contradição com o gabarito de seções (R191) e da diferença para o R138 (R009): **essas duas correções não são independentes**, e os números abaixo não substituem os de (a) como medida de concordância.

| caso | grupo | na revisão | depois das correções | assistente | parser |
| --- | --- | --- | --- | --- | --- |
| R191 | sorteado | preambulo | secao | secao | secao |
| R009 | divergente | continuacao | secao | continuacao | preambulo |

| medida | revisão independente | com as correções do autor |
| --- | --- | --- |
| acordos nos 30 sorteados (Wilson 95%; kappa) | 26 (70–95%; 0.80) | 27 (74–97%; 0.84) |
| nas 14 divergências: assistente / parser / nenhum | 7 / 3 / 4 | 6 / 3 / 5 |
| discordâncias autor × assistente nos 44 | 11 | 11 |
