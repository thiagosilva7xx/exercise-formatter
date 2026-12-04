# Linha de base no corpus sintético

Gerado por `experiments/medicao/linha_de_base.py` (casamento por número e texto >= 0,9; o marcador do gabarito é ignorado).
Dados completos por template em `linha_de_base.csv`. **Etapa 5: train e val medidos de novo; o test não foi re-medido** (já usado duas vezes) e mantém a última medição, da etapa 4.
**Seções:** os títulos auxiliares ("Exercícios", "Questões", "Gabarito", "Respostas", "Resolução" e variantes, só com essas palavras) saem dos dois lados antes do F1 de seções; o programa os devolve como seção e eles são contados à parte (`secoes_auxiliares` em `por_pdf.csv`).

## F1 por conjunto

| conjunto | exercícios (esp./obt.) | F1 exerc. | soluções (esp./obt.) | F1 sol. | seções (esp./obt.) | F1 seç. |
| --- | --- | --- | --- | --- | --- | --- |
| train | 1088/1088 | 1.0000 | 906/906 | 1.0000 | 217/221 | 0.9589 |
| val | 193/193 | 1.0000 | 165/165 | 1.0000 | 34/41 | 0.9067 |
| test | 301/301 | 1.0000 | 261/261 | 1.0000 | 36/51 | 0.8276 |

## Antes e depois (F1 de exercícios / soluções / seções)

| conjunto | exercícios antes | depois | soluções antes | depois | seções antes | depois |
| --- | --- | --- | --- | --- | --- | --- |
| train | 0.7768 | 1.0000 | 0.5449 | 1.0000 | 0.9231 | 0.9589 |
| val | 0.8049 | 1.0000 | 0.6420 | 1.0000 | 0.6557 | 0.9067 |
| test | 0.7993 | 1.0000 | 0.7571 | 1.0000 | 0.1368 (def. antiga) | 0.8276 |

## F1 por template (do pior ao melhor em exercícios)

| template | conjunto | PDFs | exerc. esp./obt. | F1 exerc. | F1 sol. | F1 seç. | descrição |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T01 | train | 8 | 48/48 | 1.0000 | 1.0000 | 1.0000 | Prova classica de Matematica A4 1 coluna com secao sombreada fracao em |
| T02 | train | 8 | 48/48 | 1.0000 | 1.0000 | 1.0000 | Simulado A4 2 colunas estilo ENEM com barra colorida poema centralizad |
| T03 | train | 8 | 48/48 | 1.0000 | 1.0000 | 1.0000 | Lista Carta 1 coluna com fundo decorativo cartoes com sombra numeracao |
| T04 | train | 8 | 48/48 | 1.0000 | 1.0000 | 1.0000 | Avaliacao interdisciplinar A4 2 colunas secoes sem numero alternativas |
| T35 | test | 8 | 48/48 | 1.0000 | 1.0000 | 0.6667 | Teste A4 2 colunas com secao sombreada fracao empilhada figura com leg |
| T37 | test | 8 | 48/48 | 1.0000 | 1.0000 | 1.0000 | Teste A4 2 colunas com barras coloridas alternativas 4 por linha tabel |
| T06 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Lista intensiva Carta 2 colunas com numeracao entre parenteses algaris |
| T07 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Prova A4 2 colunas com numeracao Questao 1 alternativas a. 2 por linha |
| T08 | train | 7 | 42/42 | 1.0000 | 1.0000 | 0.6667 | Avaliacao Carta 1 coluna com numeracao por secao 1 - algarismos romano |
| T10 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Caderno A4 2 colunas de Linguagens com poemas centralizado e a esquerd |
| T13 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Simulado A4 2 colunas com barras coloridas multiplas fracao empilhada  |
| T14 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Caderno de atividades Carta 1 coluna com secoes explicativas subtitulo |
| T16 | train | 7 | 42/42 | 1.0000 | 1.0000 | 0.0000 | Lista A4 2 colunas de Matematica com fracoes empilhadas alternativas 4 |
| T17 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Prova Carta 2 colunas de Humanidades com secoes sem numero poema a esq |
| T19 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Simulado A4 2 colunas de Humanas com barras coloridas alternativas 4 p |
| T22 | train | 7 | 42/42 | 1.0000 | 1.0000 | 0.9333 | Avaliacao Carta 2 colunas de Linguagens com poema centralizado enuncia |
| T23 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Prova A4 2 colunas com itens VF figuras sem legenda tabela e gabarito  |
| T25 | train | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Simulado Carta 2 colunas multidisciplinar com barras coloridas fracao  |
| T28 | train | 7 | 42/42 | 1.0000 | 1.0000 | 0.0000 | Prova mista A4 2 colunas com questoes abertas e multipla escolha fraca |
| T29 | val | 7 | 42/42 | 1.0000 | 1.0000 | 1.0000 | Validacao A4 2 colunas com numeracao por secao Questao 1 caixa explica |
| T40 | test | 7 | 42/42 | 1.0000 | 1.0000 | 0.0000 | Teste A4 2 colunas com alternativas 4 por linha fracao empilhada figur |
| T38 | test | 8 | 40/40 | 1.0000 | 1.0000 | 1.0000 | Teste Carta 1 coluna com itens VF marca dagua enunciados longos e sem  |
| T33 | val | 6 | 36/36 | 1.0000 | 1.0000 | 1.0000 | Validacao A4 2 colunas com barra colorida texto compartilhado figura s |
| T05 | train | 7 | 35/35 | 1.0000 | 1.0000 | 1.0000 | Caderno A4 1 coluna com questoes abertas itens a b c questoes VF caixa |
| T09 | train | 7 | 35/35 | 1.0000 | 1.0000 | 1.0000 | Lista A4 1 coluna com fundo de pagina inteira cartoes com sombra barra |
| T12 | train | 7 | 35/35 | 1.0000 | 1.0000 | 1.0000 | Prova A4 1 coluna com itens VF marca dagua enunciados longos tabela e  |
| T15 | train | 7 | 35/35 | 1.0000 | 1.0000 | 1.0000 | Avaliacao A4 1 coluna com fundo decorativo cartoes com sombra textos c |
| T18 | train | 7 | 35/35 | 1.0000 | 1.0000 | 1.0000 | Caderno misto A4 1 coluna com questoes abertas e multipla escolha enun |
| T27 | train | 7 | 35/35 | 1.0000 | 1.0000 | 1.0000 | Caderno Carta 1 coluna com fundo de pagina inteira marca dagua alterna |
| T30 | val | 7 | 35/35 | 1.0000 | 1.0000 | 1.0000 | Validacao Carta 1 coluna com cartoes sombreados barra colorida poema c |
| T42 | test | 7 | 35/35 | 1.0000 | 1.0000 | 1.0000 | Teste final A4 1 coluna com fundo de pagina inteira cartoes sombreados |
| T36 | test | 8 | 32/32 | 1.0000 | 1.0000 | 1.0000 | Teste Carta 1 coluna com fundo de pagina inteira cartoes sombreados po |
| T11 | train | 7 | 28/28 | 1.0000 | 1.0000 | 0.8000 | Lista Carta 2 colunas com questoes abertas itens a b c numeracao por s |
| T20 | train | 7 | 28/28 | 1.0000 | 1.0000 | 1.0000 | Lista Carta 1 coluna com numeracao por secao QUESTAO 01 fundo de pagin |
| T21 | train | 7 | 28/28 | 1.0000 | 1.0000 | 1.0000 | Prova discursiva A4 1 coluna com questoes abertas itens a b c caixa ex |
| T24 | train | 7 | 28/28 | 1.0000 | 1.0000 | 1.0000 | Caderno A4 1 coluna com secoes sem numero poema a esquerda cartoes com |
| T26 | train | 7 | 28/28 | 1.0000 | 1.0000 | 1.0000 | Lista A4 1 coluna com numeracao Q1 por secao algarismos romanos I - en |
| T31 | val | 7 | 28/28 | 1.0000 | 1.0000 | 0.0000 | Validacao A4 1 coluna com fundo de pagina inteira cartoes sombreados f |
| T32 | val | 7 | 28/28 | 1.0000 | 1.0000 | 1.0000 | Validacao Carta 2 colunas com numeracao por secao Q1 secoes sem numero |
| T39 | test | 7 | 28/28 | 1.0000 | 1.0000 | 1.0000 | Teste A4 1 coluna com secoes sem numero poema a esquerda rascunho e ga |
| T41 | test | 7 | 28/28 | 1.0000 | 1.0000 | 1.0000 | Teste Carta 2 colunas com questoes abertas itens a b c rascunho e gaba |
| T34 | val | 6 | 24/24 | 1.0000 | 1.0000 | 1.0000 | Validacao A4 1 coluna com questoes abertas itens a b c caixa explicati |

## Acurácia por papel de bloco (train e val; o papel lido é inferido da estrutura, ver `medir.py`)

| papel | blocos | acurácia |
| --- | --- | --- |
| alternative | 5085 | 0.1241 |
| answer_key_heading | 155 | 0.0000 |
| answer_key_subheading | 94 | 0.0000 |
| cover | 461 | 0.0325 |
| exercise_continuation | 663 | 0.6606 |
| exercise_start | 1281 | 1.0000 |
| figure_caption | 116 | 0.0000 |
| footer | 439 | 0.0000 |
| header | 439 | 0.0342 |
| noise | 235 | 0.0000 |
| page_number | 439 | 0.0000 |
| section_body | 193 | 0.8187 |
| section_title | 336 | 0.9375 |
| shared_text | 205 | 0.0000 |
| solution_continuation | 80 | 1.0000 |
| solution_start | 1071 | 0.8861 |
| subject_heading | 85 | 0.0000 |

## Diagnóstico

**Resolvido na etapa 5** (train e val; o test não foi medido): soluções de T02, T07, T08, T19 (formatos "1-D:", "1-B •", "1-B |" e "Seção N - Questão M:" lidos só depois do título do gabarito),
exercícios de T11 (um número depois de uma linha que termina em operador, "0 ≤ x ≤" / "11.", não é exercício) e a seção extra "EF)" de T06 e da maioria de T16 e T28 (título com mais ")" do que "(" é o fim de um título quebrado).
F1 de soluções em train 0,9763 → 1,0000; de seções em train 0,9091 → 0,9589; exercícios 1,0000 em train e val.

**Os 5 piores templates restantes de train e val** (média dos três F1; todos com exercícios e soluções 1,0, o que pesa é a seção):

1. **T16** (train, 0,667): 1 seção extra em 7 PDFs (esperadas 0): um fragmento do título da escola quebrado em linhas ("BIMESTRAL DE MATEMÁTICA (ÁLGEBRA E FUNÇÕES)...") sem parêntese desbalanceado, que `_title_before_first_exercise` toma pela seção do primeiro exercício.
2. **T28** (train, 0,667): a mesma causa ("CIÊNCIAS (8º Ano EF)" em 1 PDF).
3. **T31** (val, 0,667): 7 seções extras em 7 PDFs ("MATEMÁTICA APLICADA (6º Ano EF)", a última linha do título da prova, em fonte de título).
4. **T08** (train, 0,889): 7 de 14 seções esperadas; falta o título da primeira seção ("Formação Econômica e Rotas Comerciais"), que provavelmente fica no preâmbulo por ser o único parágrafo em destaque antes do primeiro exercício (causa não verificada), e os subtítulos do gabarito ("1 · Formação...") não entram como seção.
5. **T11** (train, 0,933): 21 seções obtidas para 14 esperadas: o fragmento do título da prova ("ANALÍTICA (1º Ano EM)") vira seção extra, como em T16.

Fora do top 5: T22 (0,978; 16 seções para 14, o mesmo fragmento do título em 2 PDFs). Tentei juntar na extração os blocos de título de fonte grande colados (o título da prova numa seção só): piorou
(train, seções 0,9589 → 0,9091), porque o título inteiro passa a ser o último parágrafo grande antes do 1º exercício, com o cabeçalho corrente no preâmbulo, e vira a seção do exercício 1. Foi revertido; ver `docs/limitacoes-conhecidas.md`.

**Seções:** F1 0,96 em train e 0,91 em val (0,83 em test, da etapa 4); o que resta são extras de fragmentos do título da prova e a falta de revocação nos gabaritos com subtítulos.
