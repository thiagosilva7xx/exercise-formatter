# Confiança dos exercícios: diagnóstico (sem mudar regra)

Gerado por `experiments/medicao/confianca.py`. PDFs reais e próprios de validação + o SAS 6º ano.

## Distribuição por PDF

| PDF | itens | alta | média | baixa |
| --- | --- | --- | --- | --- |
| 2024_SISTEMATICA2_6oANO_prova.pdf.pdf | 55 | 21 | 23 | 11 |
| 2024_SISTEMATICA2_7oANO_prova.pdf.pdf | 55 | 21 | 24 | 10 |
| C5 - TEORIA.pdf | 7 | 0 | 7 | 0 |
| C5E1.pdf | 29 | 0 | 0 | 29 |
| C5E2.pdf | 35 | 0 | 0 | 35 |
| C6E1.pdf | 50 | 0 | 0 | 50 |
| C6E2.pdf | 44 | 0 | 0 | 44 |
| Geometria Analitica - Ponto e Reta 3a serie.pdf | 98 | 0 | 0 | 98 |
| Geometria Euclidiana - Posicao Diedros e Plano Bissetor 1a s | 70 | 0 | 0 | 70 |
| Isomeria Geometrica e Optica - Guia Rapido.pdf | 15 | 3 | 4 | 8 |
| MHS Pendulo e Massa-Mola - Lista de Exercicios.pdf | 16 | 3 | 13 | 0 |
| Matematica Basica - Lista de Exercicios (do comeco).pdf | 1 | 0 | 0 | 1 |
| Simulado_ENEM_Mat_3serie.pdf | 18 | 7 | 5 | 6 |
| aquecimento-física-Fenômenos Ondulatórios-25-11-2021-e965db2 | 15 | 1 | 4 | 10 |
| edital-no-019-2023-resultado-final-do-concurso-seed-2022.pdf | 0 | 0 | 0 | 0 |
| lista_questoes_selecionadas_24-09-2026_19h20.pdf | 57 | 0 | 0 | 57 |
| **todos** | 565 | 56 | 80 | 429 |

## Os 5 motivos mais frequentes de cada nível

**alta** (56 itens)
- (sem avisos)

**média** (80 itens)
- 1888× trecho em fonte matemática — extração de PDF não garante ordem nem correção de fórmulas, revisar manualmente: 
- 28× contém imagem: o conteúdo da figura não é lido como texto
- 22× posição de subscrito/sobrescrito inferida pela geometria (PDF) em # trecho(s), ex.: "…": revisar
- 11× contém # imagens: o conteúdo das figuras não é lido como texto
- 8× # fração(ões) empilhada(s) em fonte comum reconstruída(s) a partir de linhas separadas do PDF (numerador e den

**baixa** (429 itens)
- 5501× trecho em fonte matemática — extração de PDF não garante ordem nem correção de fórmulas, revisar manualmente: 
- 424× identificador duplicado no documento: #
- 113× posição de subscrito/sobrescrito inferida pela geometria (PDF) em # trecho(s), ex.: "…": revisar
- 80× a numeração recomeça numa página nova sem um título de seção que diga se a lista é de enunciados ou de soluçõe
- 76× numeração regride ou repete (anterior #, encontrado #): possível marcador falso-positivo

## Itens corretos por nível (só onde há gabarito por item: Geometria Analítica)

| nível | itens | corretos | fração |
| --- | --- | --- | --- |
| alta | 0 | 0 | n/d |
| média | 0 | 0 | n/d |
| baixa | 98 | 98 | 1.00 |

## Leitura

1. **Regra mal calibrada:** "identificador duplicado no documento" (424 itens em baixa) trata como erro o caso normal de um documento com enunciados **e** soluções, que repetem os números; no Geometria, os 98 itens saem em baixa e os 98 estão corretos (1..49 duas vezes).
2. **Regra mal calibrada:** "trecho em fonte matemática" é um aviso por trecho (7.389 ocorrências) que rebaixa o item sem dizer se a fórmula foi reconstruída ou só usa fonte de matemática; nos PDFs de LaTeX (C5/C6, Geometria, lista de questões: 29 a 98 itens cada) nenhum item chega a alta.
3. **Regra mal calibrada:** "numeração recomeça numa página nova sem título" (80) e "numeração regride ou repete" (76) dispararam em listas de enunciados seguidas de soluções, que são legítimas; o aviso vale só quando não há título de seção ou de gabarito.
4. **Dúvida real (o aviso é honesto):** "contém imagem" (39), "posição de subscrito/sobrescrito inferida pela geometria" (135) e "fração empilhada reconstruída" (8) dizem o que o programa de fato não sabe conferir; ficam em média.
5. **Limite da medição:** só o Geometria tem correção por item, então só ele mostra a baixa que está certa (98 de 98); a calibração dos outros níveis só se mede com o gabarito sintético (`medir.py`), e o item 2 acima deve ser o primeiro a ser reavaliado com ele.
