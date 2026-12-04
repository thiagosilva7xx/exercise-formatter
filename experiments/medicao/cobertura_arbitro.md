# Cobertura do árbitro

Gerado por `experiments/medicao/cobertura_arbitro.py`: train e val do corpus sintético (o test não entra) e os blocos errados conhecidos dos PDFs reais (`docs/gold_blocos_reais.csv`). Bloco errado: o grupo do rótulo do parser difere do rótulo do gabarito (exercício, solução, seção ou 'não abre nada').

## Blocos por ponto de decisão e confiança (train e val)

Seções e títulos grandes não têm confiança própria no modelo do documento: a política de consulta dá a elas a da base de leitura (`arbitro.CONFIANCA_DA_BASE`: palavra de seção = alta, numeração ou capítulo = média, só fonte maior = baixa; título grande que o parser recusou = baixa).

| ponto | confiança | blocos | errados | % certos | sem bloco no gabarito |
| --- | --- | --- | --- | --- | --- |
| exercicio | alta | 1019 | 0 | 100.0 | 0 |
| exercicio | media | 262 | 0 | 100.0 | 0 |
| secao | alta | 240 | 0 | 100.0 | 0 |
| secao | media | 171 | 0 | 100.0 | 0 |
| secao | baixa | 91 | 18 | 80.2 | 0 |
| solucao | alta | 656 | 0 | 100.0 | 0 |
| solucao | media | 181 | 0 | 100.0 | 0 |
| solucao | baixa | 234 | 0 | 100.0 | 0 |
| titulo_recusado | baixa | 462 | 7 | 98.5 | 0 |

## Erros por confiança do parser (train e val)

| confiança | blocos | errados | chega ao árbitro |
| --- | --- | --- | --- |
| alta | 1915 | 0 | não |
| media | 614 | 0 | sim |
| baixa | 787 | 25 | sim |

Erros de rótulo em blocos que o árbitro vê: **25 de 25**.

### Erros (train e val), por template

| template | ponto | confiança | parser | certo | PDFs |
| --- | --- | --- | --- | --- | --- |
| T08 | titulo_recusado | baixa | preambulo | secao | 7 |
| T11 | secao | baixa | secao | preambulo | 4 |
| T11 | secao | baixa | secao | titulo_do_documento | 3 |
| T16 | secao | baixa | secao | titulo_do_documento | 1 |
| T22 | secao | baixa | secao | preambulo | 2 |
| T28 | secao | baixa | secao | preambulo | 1 |
| T31 | secao | baixa | secao | preambulo | 4 |
| T31 | secao | baixa | secao | titulo_do_documento | 3 |

## Seções do gabarito que a leitura não leu (omissões; train e val)

Total: 7; o título é um candidato grande que o árbitro vê (``titulo_recusado``): 7; **fora do alcance** (nunca chega ao árbitro): 0.

| template | PDFs | seção | chega ao árbitro |
| --- | --- | --- | --- |
| T08 | 7 | Formação Econômica e Rotas Comerciais | sim |

## PDFs reais: blocos errados conhecidos (`docs/gold_blocos_reais.csv`)

| PDF | pág. | bloco | parser | confiança | certo | chega ao árbitro |
| --- | --- | --- | --- | --- | --- | --- |
| Isomeria Geometrica e Optica - G | 3 | 1. Em cada C da dupla | exercicio | alta | passo_de_teoria | não |
| Isomeria Geometrica e Optica - G | 3 | 2. Prioritários do mesmo lado | exercicio | media | passo_de_teoria | sim |
| Isomeria Geometrica e Optica - G | 4 | 1. Descarte os carbonos de dupla ou trip | exercicio | alta | passo_de_teoria | não |
| Isomeria Geometrica e Optica - G | 4 | 2. Descarte –CH3 e –CH2– | exercicio | media | passo_de_teoria | sim |
| Isomeria Geometrica e Optica - G | 4 | 3. Nos que sobraram, compare os 4 grupos | exercicio | media | passo_de_teoria | sim |
| 2024_SISTEMATICA2_7oANO_prova.pd | 2 | Língua Portuguesa – Questões de 01 a 10 | preambulo | baixa | secao | sim |

Chegam ao árbitro: 4 de 6.
