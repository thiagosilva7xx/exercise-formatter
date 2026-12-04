# O LLM e o TF-IDF nos casos reais, com o gold revisado (recalculado com duas correções do autor)

Gerado por `experiments/medicao/llm_reais_estatisticas.py`. Gold: `docs/gold_blocos_reais.csv`, rótulo final (o do autor nos 49 casos que ele revisou e que seguem decididos; nos outros, o do assistente). **199 casos da folha decididos**; os 6 da etapa 6 (escolhidos por serem erros do parser) ficam fora de todas as taxas. Árbitros: o parser (`NullArbiter`), o LLM Q4_K_M e o TF-IDF, os dois com **τ = 0.5, confiança `pre` (antes da gramática)**, escolhidos só no val na 7B; as respostas do modelo são as gravadas na 7B (não foi rodado de novo, exceto o(s) caso(s) sem resposta, coletado(s) depois). Certo = o grupo do rótulo é o do humano. Entre colchetes, o intervalo de Wilson de 95%.

## Acerto por árbitro, correções e danos

| árbitro | acerto | corrigiu | estragou | trocas |
| --- | --- | --- | --- | --- |
| parser (NullArbiter) | 187/199 = 94.0% [90–97] | 0 | 0 | 0 |
| LLM Q4_K_M, τ = 0.5 | 142/199 = 71.4% [65–77] | 4 | 49 | 54 |
| TF-IDF, τ = 0.5 | 183/199 = 92.0% [87–95] | 0 | 4 | 4 |
| LLM sem limiar | 141/199 = 70.9% [64–77] | 5 | 51 | 57 |
| TF-IDF sem limiar | 86/199 = 43.2% [37–50] | 1 | 102 | 103 |

Com a outra versão da confiança (a mesma τ = 0,5, só para ver; o τ foi escolhido na versão `pre`):

| árbitro | acerto | corrigiu | estragou |
| --- | --- | --- | --- |
| LLM, antes da gramática (`pre`) | 142/199 = 71.4% [65–77] | 4 | 49 |
| TF-IDF, antes da gramática (`pre`) | 183/199 = 92.0% [87–95] | 0 | 4 |
| LLM, renormalizada (`renorm`) | 141/199 = 70.9% [64–77] | 3 | 49 |
| TF-IDF, renormalizada (`renorm`) | 121/199 = 60.8% [54–67] | 0 | 66 |

## Teste exato de McNemar (decisões com τ, pareadas por caso)

| par | só o primeiro certo | só o segundo certo | p (bilateral, exato) |
| --- | --- | --- | --- |
| parser × LLM | 49 | 4 | 7.1e-11 |
| parser × TF-IDF | 4 | 0 | 0.125 |
| LLM × TF-IDF | 8 | 49 | 2.7e-08 |

## Calibração e risco–cobertura (sem limiar; a confiança do modelo na sua resposta)

### LLM Q4_K_M, confiança antes da gramática (`pre`) (n = 199)

Acerto da resposta: 141/199 = 70.9% [64–77]. **Brier 0.250**, **ECE (10 faixas) 0.202**.

| faixa de confiança | casos | confiança média | acerto |
| --- | --- | --- | --- |
| 0.0–0.1 | 5 | 0.014 | 1.000 |
| 0.1–0.2 | 1 | 0.152 | 1.000 |
| 0.3–0.4 | 1 | 0.362 | 1.000 |
| 0.4–0.5 | 4 | 0.460 | 0.500 |
| 0.5–0.6 | 13 | 0.566 | 0.538 |
| 0.6–0.7 | 13 | 0.644 | 0.615 |
| 0.7–0.8 | 20 | 0.766 | 0.450 |
| 0.8–0.9 | 27 | 0.854 | 0.593 |
| 0.9–1.0 | 115 | 0.969 | 0.800 |

Risco–cobertura (acerto no topo das respostas por confiança): topo 10% (20 casos): 95%; topo 25% (50 casos): 88%; topo 50% (100 casos): 83%; topo 75% (149 casos): 74%; topo 100% (199 casos): 71%.

### LLM Q4_K_M, confiança renormalizada (`renorm`) (n = 199)

Acerto da resposta: 141/199 = 70.9% [64–77]. **Brier 0.231**, **ECE (10 faixas) 0.191**.

| faixa de confiança | casos | confiança média | acerto |
| --- | --- | --- | --- |
| 0.3–0.4 | 2 | 0.350 | 1.000 |
| 0.4–0.5 | 4 | 0.452 | 0.500 |
| 0.5–0.6 | 10 | 0.553 | 0.500 |
| 0.6–0.7 | 12 | 0.657 | 0.500 |
| 0.7–0.8 | 16 | 0.753 | 0.625 |
| 0.8–0.9 | 26 | 0.850 | 0.538 |
| 0.9–1.0 | 129 | 0.977 | 0.791 |

Risco–cobertura (acerto no topo das respostas por confiança): topo 10% (20 casos): 100%; topo 25% (50 casos): 90%; topo 50% (100 casos): 84%; topo 75% (149 casos): 76%; topo 100% (199 casos): 71%.

### TF-IDF, confiança antes da gramática (`pre`) (n = 199)

Acerto da resposta: 86/199 = 43.2% [37–50]. **Brier 0.344**, **ECE (10 faixas) 0.321**.

| faixa de confiança | casos | confiança média | acerto |
| --- | --- | --- | --- |
| 0.0–0.1 | 48 | 0.059 | 0.583 |
| 0.1–0.2 | 52 | 0.146 | 0.519 |
| 0.2–0.3 | 29 | 0.239 | 0.414 |
| 0.3–0.4 | 34 | 0.345 | 0.206 |
| 0.4–0.5 | 22 | 0.441 | 0.227 |
| 0.5–0.6 | 5 | 0.545 | 0.400 |
| 0.6–0.7 | 1 | 0.637 | 0.000 |
| 0.7–0.8 | 1 | 0.781 | 1.000 |
| 0.8–0.9 | 3 | 0.868 | 1.000 |
| 0.9–1.0 | 4 | 0.932 | 0.250 |

Risco–cobertura (acerto no topo das respostas por confiança): topo 10% (20 casos): 45%; topo 25% (50 casos): 28%; topo 50% (100 casos): 32%; topo 75% (149 casos): 38%; topo 100% (199 casos): 43%.

### TF-IDF, confiança renormalizada (`renorm`) (n = 199)

Acerto da resposta: 86/199 = 43.2% [37–50]. **Brier 0.279**, **ECE (10 faixas) 0.212**.

| faixa de confiança | casos | confiança média | acerto |
| --- | --- | --- | --- |
| 0.3–0.4 | 16 | 0.365 | 0.312 |
| 0.4–0.5 | 55 | 0.448 | 0.509 |
| 0.5–0.6 | 42 | 0.553 | 0.262 |
| 0.6–0.7 | 30 | 0.660 | 0.267 |
| 0.7–0.8 | 16 | 0.747 | 0.312 |
| 0.8–0.9 | 21 | 0.867 | 0.619 |
| 0.9–1.0 | 19 | 0.937 | 0.842 |

Risco–cobertura (acerto no topo das respostas por confiança): topo 10% (20 casos): 85%; topo 25% (50 casos): 64%; topo 50% (100 casos): 45%; topo 75% (149 casos): 42%; topo 100% (199 casos): 43%.

## Os 6 casos da etapa 6 (fora das taxas)

| caso | ponto | humano | parser | LLM (resposta) | TF-IDF (resposta) |
| --- | --- | --- | --- | --- | --- |
| R6:titulo_recusado@927 | titulo_recusado | secao | preambulo | secao | secao |
| R6:exercicio@3708 | exercicio | passo_de_teoria | exercicio | passo_de_teoria | passo_de_teoria |
| R6:exercicio@3782 | exercicio | passo_de_teoria | exercicio | passo_de_teoria | passo_de_teoria |
| R6:exercicio@5544 | exercicio | passo_de_teoria | exercicio | passo_de_teoria | passo_de_teoria |
| R6:exercicio@5588 | exercicio | passo_de_teoria | exercicio | passo_de_teoria | passo_de_teoria |
| R6:exercicio@5631 | exercicio | passo_de_teoria | exercicio | passo_de_teoria | passo_de_teoria |

## O que mudou frente à 7B

A coluna "7B (relatório)" são os números publicados (194 casos, rótulos do assistente); "7B reproduzido" refaz a conta com o mesmo código sobre os casos de então (194), para provar que a diferença vem do gold e não do código.

| medida | 7B (relatório) | 7B reproduzido | gold revisado |
| --- | --- | --- | --- |
| casos da folha decididos | 194 | 194 | 199 |
| parser: acerto | 185/194 | 185/194 | 187/199 |
| LLM τ = 0.5: acerto | 141/194 | 141/194 | 142/199 |
| TF-IDF τ = 0.5: acerto | 181/194 | 181/194 | 183/199 |
| LLM: danos / correções | 47 / 3 | 47 / 3 | 49 / 4 |
| McNemar parser × LLM (p) | 4e-11 | 3.7e-11 | 7.1e-11 |

Casos em que a correção de um árbitro mudou por causa do gold (arbitro, caso, antes → depois; `—` = o caso não existia nesse gold):

- parser: R003:secao@12357: — → certo
- parser: R004:titulo_recusado@45: certo → —
- parser: R009:titulo_recusado@7467: certo → errado
- parser: R039:titulo_recusado@0: certo → errado
- parser: R041:titulo_recusado@36830: — → certo
- parser: R072:titulo_recusado@18219: — → certo
- parser: R087:titulo_recusado@31572: — → certo
- parser: R091:titulo_recusado@4: certo → errado
- parser: R138:titulo_recusado@6594: certo → errado
- parser: R147:secao@56: errado → certo
- parser: R168:titulo_recusado@30135: — → certo
- parser: R176:titulo_recusado@1070: certo → errado
- parser: R177:titulo_recusado@2743: errado → certo
- parser: R197:titulo_recusado@32823: — → certo
- llm: R003:secao@12357: — → certo
- llm: R004:titulo_recusado@45: certo → —
- llm: R009:titulo_recusado@7467: certo → errado
- llm: R039:titulo_recusado@0: errado → certo
- llm: R041:titulo_recusado@36830: — → errado
- llm: R072:titulo_recusado@18219: — → certo
- llm: R087:titulo_recusado@31572: — → errado
- llm: R091:titulo_recusado@4: errado → certo
- llm: R098:titulo_recusado@253: certo → errado
- llm: R138:titulo_recusado@6594: certo → errado
- llm: R147:secao@56: errado → certo
- llm: R168:titulo_recusado@30135: — → errado
- llm: R176:titulo_recusado@1070: certo → errado
- llm: R177:titulo_recusado@2743: errado → certo
- llm: R197:titulo_recusado@32823: — → errado
- tfidf: R003:secao@12357: — → certo
- tfidf: R004:titulo_recusado@45: certo → —
- tfidf: R009:titulo_recusado@7467: certo → errado
- tfidf: R039:titulo_recusado@0: certo → errado
- tfidf: R041:titulo_recusado@36830: — → certo
- tfidf: R072:titulo_recusado@18219: — → certo
- tfidf: R087:titulo_recusado@31572: — → certo
- tfidf: R091:titulo_recusado@4: certo → errado
- tfidf: R138:titulo_recusado@6594: certo → errado
- tfidf: R147:secao@56: errado → certo
- tfidf: R168:titulo_recusado@30135: — → certo
- tfidf: R176:titulo_recusado@1070: certo → errado
- tfidf: R177:titulo_recusado@2743: errado → certo
- tfidf: R197:titulo_recusado@32823: — → certo

Total: 43 mudanças de correção; elas vêm de (i) rótulos que o autor mudou, (ii) os 6 casos que eram `nao_sei` e entraram, (iii) o R004, que saiu.

## O que mudou com as duas correções do autor

Depois da revisão, o autor corrigiu dois rótulos (R009: continuacao → secao; R191: preambulo → secao). Nenhuma resposta do modelo foi consultada de novo: os casos são os mesmos, só o rótulo humano mudou, e as respostas gravadas na 7B (e a única coletada depois) foram reaproveitadas. A coluna "revisão (relatório)" são os números publicados; "revisão reproduzida" refaz a conta com este código e os dois rótulos de antes.

| medida | revisão (relatório) | revisão reproduzida | com as correções |
| --- | --- | --- | --- |
| parser: acerto | 187/199 | 187/199 | 187/199 = 94.0% [90–97] |
| LLM τ = 0.5: acerto | 142/199 | 142/199 | 142/199 = 71.4% [65–77] |
| LLM: correções / danos | 4 / 49 | 4 / 49 | 4 / 49 |
| TF-IDF τ = 0.5: acerto | 183/199 | 183/199 | 183/199 = 92.0% [87–95] |
| TF-IDF: correções / danos | 0 / 4 | 0 / 4 | 0 / 4 |
| McNemar parser × LLM (p) | 7.1e-11 | 7.1e-11 | 7.1e-11 |
| McNemar parser × TF-IDF (p) | 0.125 | 0.125 | 0.125 |
| McNemar LLM × TF-IDF (p) | 2.7e-08 | 2.7e-08 | 2.7e-08 |
| LLM sem limiar: acerto da resposta; Brier; ECE (`pre`) | 141/199; 0.251; 0.202 | 141/199; 0.251; 0.202 | 141/199; 0.250; 0.202 |
| TF-IDF sem limiar: acerto da resposta; Brier; ECE (`pre`) | 88/199; 0.350; 0.321 | 88/199; 0.350; 0.321 | 86/199; 0.344; 0.321 |

Casos em que a correção de um árbitro (com τ) mudou da revisão para as correções:

- parser: R191:secao@7891 (resposta `secao`): errado → certo
- parser: R009:titulo_recusado@7467 (resposta `preambulo`): certo → errado
- llm: R191:secao@7891 (resposta `secao`): errado → certo
- llm: R009:titulo_recusado@7467 (resposta `preambulo`): certo → errado
- tfidf: R191:secao@7891 (resposta `secao`): errado → certo
- tfidf: R009:titulo_recusado@7467 (resposta `preambulo`): certo → errado

Total: 6 mudanças. Certo = o grupo do rótulo é o do humano; `preambulo` e `continuacao` são o mesmo grupo (não abrem nada) e `secao` é outro.
