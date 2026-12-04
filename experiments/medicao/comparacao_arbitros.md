# Medição com e sem árbitro

Gerado por `experiments/medicao/comparar_arbitros.py` (train e val do corpus sintético e os 17 PDFs reais; o test não entra). `nenhum` é a leitura de sempre; `oraculo` usa o gabarito por bloco (o teto de ganho de qualquer modelo; só train e val); `aleatorio` escolhe um rótulo qualquer do conjunto permitido, com confiança 1,0 (o piso e o teste do invariante); `fake` é um `FakeArbiter` que sempre mantém (confere o encanamento). Limiar do modelo 0,9; teto de 120 consultas por documento.

## train

| árbitro | F1 exerc. | F1 sol. | F1 seç. | consultados | trocas | corrigiram | estragaram | sem gabarito | taxa de dano |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nenhum | 1.0000 | 1.0000 | 0.9589 | 0 | 0 | 0 | 0 | 0 | — |
| oraculo | 1.0000 | 1.0000 | 1.0000 | 1146 | 18 | 18 | 0 | 0 | 0.000 |
| aleatorio (semente 1) | 0.8734 | 0.8993 | 0.4264 | 1146 | 422 | 5 | 417 | 0 | 0.988 |
| aleatorio (semente 2) | 0.8815 | 0.8963 | 0.3872 | 1146 | 441 | 2 | 439 | 0 | 0.995 |
| aleatorio (semente 3) | 0.8689 | 0.9095 | 0.3934 | 1146 | 425 | 9 | 416 | 0 | 0.979 |
| fake | 1.0000 | 1.0000 | 0.9589 | 1146 | 0 | 0 | 0 | 0 | — |

## val

| árbitro | F1 exerc. | F1 sol. | F1 seç. | consultados | trocas | corrigiram | estragaram | sem gabarito | taxa de dano |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nenhum | 1.0000 | 1.0000 | 0.9067 | 0 | 0 | 0 | 0 | 0 | — |
| oraculo | 1.0000 | 1.0000 | 1.0000 | 255 | 7 | 7 | 0 | 0 | 0.000 |
| aleatorio (semente 1) | 0.8966 | 0.8380 | 0.2597 | 255 | 114 | 2 | 112 | 0 | 0.982 |
| aleatorio (semente 2) | 0.9275 | 0.8699 | 0.2899 | 255 | 100 | 6 | 94 | 0 | 0.940 |
| aleatorio (semente 3) | 0.9081 | 0.8926 | 0.2535 | 255 | 96 | 5 | 91 | 0 | 0.948 |
| fake | 1.0000 | 1.0000 | 0.9067 | 255 | 0 | 0 | 0 | 0 | — |

## 17 PDFs reais

Sem gabarito por bloco: o oráculo (`oraculo_csv`) só conhece os 200 blocos de `docs/gold_blocos_reais.csv` (15 com rótulo diferente do do parser); "fora do gold" são trocas que não dá para julgar. "Conferem" é a contagem exercícios / soluções / seções contra `gold_real.csv` nos PDFs de status `ok`.

| árbitro | consultados | cortados pelo teto | trocas | corrigiram (dos 15 errados do gold) | fora do gold | conferem | divergem |
| --- | --- | --- | --- | --- | --- | --- | --- |
| nenhum | 0 | 0 | 0 | 0 | 0 | 8 de 11 | 2024_SISTEMATICA2_7oANO_, Geometria Euclidiana - P, Isomeria Geometrica e Op |
| aleatorio (semente 1) | 751 | 1564 | 287 | 6 | 219 | 1 de 11 | 2024_SISTEMATICA2_7oANO_, C5 - TEORIA.pdf, Geometria Analitica - Po, Geometria Euclidiana - P, Isomeria Geometrica e Op, MHS Pendulo e Massa-Mola, Matematica Basica - List, Simulado_ENEM_Mat_3s, aquecimento-física-Fenôm, lista_questoes_seleciona |
| aleatorio (semente 2) | 751 | 1564 | 285 | 3 | 217 | 1 de 11 | 2024_SISTEMATICA2_7oANO_, C5 - TEORIA.pdf, Geometria Analitica - Po, Geometria Euclidiana - P, Isomeria Geometrica e Op, MHS Pendulo e Massa-Mola, Matematica Basica - List, Simulado_ENEM_Mat_3s, aquecimento-física-Fenôm, lista_questoes_seleciona |
| aleatorio (semente 3) | 751 | 1564 | 308 | 3 | 233 | 1 de 11 | 2024_SISTEMATICA2_7oANO_, C5 - TEORIA.pdf, Geometria Analitica - Po, Geometria Euclidiana - P, Isomeria Geometrica e Op, MHS Pendulo e Massa-Mola, Matematica Basica - List, Simulado_ENEM_Mat_3s, aquecimento-física-Fenôm, lista_questoes_seleciona |
| fake | 751 | 1564 | 0 | 0 | 0 | 8 de 11 | 2024_SISTEMATICA2_7oANO_, Geometria Euclidiana - P, Isomeria Geometrica e Op |
| oraculo_csv | 751 | 1564 | 11 | 11 | 0 | 9 de 11 | Geometria Euclidiana - P, Isomeria Geometrica e Op |
