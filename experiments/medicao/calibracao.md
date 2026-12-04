# Calibração da confiança

Meta: alta >= 95% corretos, média entre 80% e 95%, baixa abaixo de 80%. Gerado por `experiments/medicao/calibracao.py`. Corpus sintético: só train e val.

## Corpus sintético (train e val; exercícios e soluções)

**Antes (antes de calibrar)**

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 303 | 303 | 1.00 |
| média | 80 | 74 | 0.93 |
| baixa | 1354 | 1052 | 0.78 |

**Depois da calibração das regras**

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 726 | 726 | 1.00 |
| média | 197 | 191 | 0.97 |
| baixa | 814 | 512 | 0.63 |

**Depois dos marcadores, do tipo da lista pelo título e dos fragmentos (etapa 4)**

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 1564 | 1564 | 1.00 |
| média | 380 | 374 | 0.98 |
| baixa | 260 | 212 | 0.82 |

**Depois da etapa 5 (capítulo.item, gabaritos sem marcador comum, operador no fim da linha, título quebrado) (HEAD)**

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 1675 | 1675 | 1.00 |
| média | 443 | 443 | 1.00 |
| baixa | 234 | 234 | 1.00 |

## Geometria Analítica (49 + 49)

**Antes (antes de calibrar)**

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 0 | 0 | n/d |
| média | 0 | 0 | n/d |
| baixa | 98 | 98 | 1.00 |

**Depois da calibração das regras**

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 0 | 0 | n/d |
| média | 76 | 76 | 1.00 |
| baixa | 22 | 22 | 1.00 |

**Depois dos marcadores, do tipo da lista pelo título e dos fragmentos (etapa 4)**

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 0 | 0 | n/d |
| média | 76 | 76 | 1.00 |
| baixa | 22 | 22 | 1.00 |

**Depois da etapa 5 (capítulo.item, gabaritos sem marcador comum, operador no fim da linha, título quebrado) (HEAD)**

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 0 | 0 | n/d |
| média | 76 | 76 | 1.00 |
| baixa | 22 | 22 | 1.00 |

## Leitura

**Meta:** alta >= 95%, média entre 80% e 95%, baixa abaixo de 80%. No corpus sintético (train e val, etapa 5), a **alta** tem 1.675 itens, todos corretos (100%: atingida). A **média** tem 443 itens, todos corretos, e a **baixa** 234, também todos corretos: as duas estão **acima** da faixa da meta, isto é, a confiança é conservadora demais (duvida de itens que estão certos). Não foi forçada: nenhuma regra de aviso foi afrouxada nesta rodada, e o corpus sintético é fácil demais para uma baixa de verdade (exercícios 1,0000 e soluções 1,0000 em train e val).

**Evolução (train e val):** a baixa tinha 1.354 itens com 78% corretos antes de calibrar, 814 com 63% depois da calibração das regras, 260 com 82% na etapa 4 e 234 com 100% agora. A queda de itens e a subida da fração correta vêm de o leitor ter passado a acertar (marcadores `Q1.`/`(1)`, "Gabarito comentado", "Resolução:" colada, formatos de resposta de gabarito, número depois de operador) e do aviso "identificador duplicado" valer só dentro da mesma seção. O que sobra em baixa é dúvida que o corpus não consegue confirmar: "solução sem exercício de mesmo número" (gabarito com marcador só reconhecido pela sequência), figuras e quebras de PDF que parecem marcador.

**Geometria Analítica:** 76 itens em média e 22 em baixa, todos corretos, igual à calibração anterior.
