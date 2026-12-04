# Limitações conhecidas (leitura de PDF)

O que **não** é garantido, medido nos 16 PDFs de validação (6 reais e 10 próprios) e na auditoria visual das folhas de
contato (`experiments/auditoria_fracoes.py` e `experiments/auditoria_figuras.py`). Cada item diz o que o teste cobre e o que
ele não cobre. A fidelidade vem do **recorte** da página original; o texto extraído continua no JSON e nos avisos.

## Figuras e fluxogramas vetoriais

- **O recorte pode sair aproximado.** Uma figura vetorial é um agrupamento de desenhos por proximidade; fluxogramas e
  infográficos complexos (setas tracejadas, caixas de destaque, chamadas com texto) podem sair com uma parte a mais ou a
  menos. Medido: o fluxograma da página 6 do guia de isomeria sai inteiro (caixas ligadas por setas que encostam nelas, com
  a anotação "Há 2 C* iguais?"), mas o rótulo "não → em geral, sem isomeria óptica" e a caixa de nota "As duas podem aparecer
  juntas" ficam fora do recorte, como texto. A faixa do cabeçalho da tabela da mesma página sai como uma segunda figura.
- **Um diagrama de mais de 70% da altura da página não é unido**: as caixas ficam separadas e o texto delas fica marcado
  («possivelmente de uma figura vetorial não reconhecida»). Isso é coberto por teste sintético; nenhum dos 16 PDFs chegou nele.
- **Figura ao lado do texto: a posição é aproximada.** Ela entra depois do último parágrafo que tem uma linha ao lado dela, e o
  exercício recebe o aviso «figura ao lado do texto: posição aproximada, confira». Das 20 laterais inspecionadas na
  auditoria, 13 estavam certas, 6 duvidosas (infográficos de duas colunas com chamadas, fluxogramas, uma figura fora de
  exercício) e 1 errada (uma caixa de resposta com os ícones do rodapé do slide), já corrigida. Nos infográficos, o "parágrafo" é o que a remontagem entrega, e não o que o
  leitor vê.
- **Figuras pequenas** (cabem em 30 x 20 pt) são descartadas, com aviso. Fundos de texto de ~45 x 21 pt (3 casos na lista de
  questões de física) ainda saem como figura: o limite é por lado, para não perder uma reta numérica fina ou uma molécula pequena.
- Uma caixa de resposta (`\boxed`) com texto dentro é moldura, não figura, mesmo com um traço na faixa de margem da página.

## Arte de fundo, cartões e ordem de leitura (PDF de diagramação)

Medido no PDF do 6º ano do SAS (32 páginas, InDesign, 50 questões), que saía com 108 páginas (131 figuras) e hoje sai com 40
(41 figuras): a causa e a regra de cada item estão no topo de `extraction/pdf_decor.py`, `pdf_order.py`, `pdf_verse.py` e
`pdf_duplicates.py`.

- **Imagem de fundo de página** (cobre 85% da área, ou 90% da largura e da altura, atrás de texto) é ignorada, com **uma**
  mensagem por documento ("32 imagens de fundo de página ignoradas: p.1-32") e o registro no JSON. A capa e a quarta capa, que
  têm arte de página inteira com texto por cima, entram na regra: o texto fica, a arte não. Uma imagem de página inteira **sem**
  texto por cima (uma página escaneada) continua sendo conteúdo.
- **Moldura de cartão** (imagem com duas linhas de texto ou mais por cima e o miolo quase todo branco) é ignorada, com a mesma
  mensagem agregada ("58 molduras de cartão ignoradas"). Perde-se a borda e a sombra da questão; o texto e as figuras de dentro ficam.
  Uma figura **quase toda branca** com texto vivo por cima (o recorte de jornal da questão 45, 94% de branco) também é tratada como
  cartão: o texto dela fica, o papel e a sombra não.
- **Ordem de leitura**: um bloco inteiro acima de outro, com sobreposição horizontal de metade ou mais, vem antes dele, mesmo que
  o PDF o desenhe depois. Resolve a barra de seção desenhada depois da questão, a foto depois do texto abaixo dela e a questão de
  baixo desenhada antes da de cima. Não reordena blocos lado a lado (colunas), páginas com mais de 600 blocos, nem uma imagem de
  1 pt no meio de uma linha, que é o que o Word grava no PDF (a figura de uma alternativa continua indo para a alternativa errada:
  `test_pdf_producers`). Nos 17 PDFs de validação só o SAS muda de ordem de exercício; nos outros, só rótulos de eixo de gráfico
  mudam de lugar, e o texto, sem os espaços, é o mesmo.
- **Título de seção** em fonte "Black" (sem "bold" no nome, mas com o bit de negrito) passa a ser reconhecido como título: as 9
  seções da prova ("Língua Portuguesa – Questões de 01 a 10", "Matemática – Questões de 11 a 20" etc.) saem em `sections`, fora do
  texto da questão anterior (o título que é o último parágrafo antes da primeira questão, com outro texto antes dele no
  preâmbulo, sai do preâmbulo). No **Word e no PDF** cada título sai como uma linha em negrito, sem numeração, logo antes da
  primeira questão que ele precede: se essa questão não está na prova (desmarcada), o título não sai; sem modelo ele sai, e com
  modelo só com "Incluir o texto introdutório". O texto de abertura que vem depois do título (se houver) continua só no JSON.
  No 7º ano do SAS o título "Língua Portuguesa" é seguido do texto de leitura da questão 1 (não é o último parágrafo antes
  dela) e fica no preâmbulo.
- **Texto da capa** ("LEIA ATENTAMENTE AS INSTRUÇÕES...", "Período de aplicação", "cartão-resposta") está no preâmbulo, e no JSON
  sempre. No Word e no PDF sai sem modelo; **com modelo** o preâmbulo fica de fora por padrão (a opção, na aba
  4, "Incluir o texto introdutório do documento original", e `--preamble` na linha de comando, o incluem).
- **Poema em bloco estreito ou centralizado** (três linhas ou mais, até 35% da largura do texto e alinhadas à esquerda, ou com
  os centros alinhados): as quebras ficam (quebra de linha no Word, estrofe num parágrafo). Um trecho de prosa **estreito** (um
  quadro de anúncio, uma legenda de balão) também guarda as quebras do PDF, e um poema de duas linhas ou de largura de texto
  continua unido. O poema "Vozes-mulheres" (questão 6) e a segunda estrofe de "Bola de meia, bola de gude" saem com versos unidos
  pelo outro mecanismo (o de blocos, na seção "Texto").
- **Texto desenhado duas vezes** no mesmo lugar (mesmo texto, caixas sobrepostas em 90% ou mais) sai uma vez, com a mensagem "texto
  duplicado removido: N (páginas; ex.: ...)" e o texto no JSON. Um texto igual em outro lugar da página não é cópia.

## Raiz quadrada e gráficos em duas colunas

- Em PDF, fórmulas com raiz quadrada a partir da segunda linha de um enunciado e gráficos vetoriais em páginas de duas colunas podem sair com o recorte incompleto.

## Frações

- **Duas frações na mesma linha, com o denominador de uma e o numerador da outra** (`x/p + y/q`, `3/15 = 1/5`) não são
  separadas com segurança: ficam só com o aviso de linha órfã. Das 10 frações que restavam, 2 são desse tipo.
- Numerador e denominador de mais de uma linha, e frações aninhadas, não são reconstruídos (`4 / (2 · 3/4)`: só a interna).
- Numerador ou denominador com símbolo não resolvido vira **imagem** no modo automático, e não `m:f` (a fórmula inline inteira
  sai como imagem).
- Em texto e JSON a fração sai `a/b` (com parênteses se houver mais de um termo); o índice ou expoente que o Unicode não tem
  sai como `_A` / `^n`. O número misto mantém o espaço ("2 1/2").

## Texto

- **Versos de poema podem sair unidos.** O PyMuPDF põe cada verso num bloco, e a remontagem une blocos consecutivos quando o de
  cima não termina em pontuação final, o de baixo começa em minúscula e a linha de cima chega à borda direita local. Medido: 2
  versos do 2024_SISTEMATICA2 passaram a uma linha só.
- Um ":" no fim de linha só deixa de encerrar o parágrafo quando a próxima linha é do mesmo bloco, mesmo tamanho de fonte e
  mesmo recuo, e a de cima chega à borda direita; um "Dados:" curto continua um parágrafo à parte.
- Linhas curtas sob o texto de outra (denominador, expoente, rótulo de figura ou de chave) que ninguém juntou ficam como parágrafo
  próprio, **com aviso**. Nos 16 PDFs: 8, todas avisadas.

## O que a suíte e o verificador medem

A suíte (testes sintéticos, gerados por código) mede o comportamento de cada regra acima, e o verificador de zero perda
(`experiments/zero_perda.py`) mede que nenhum caractere do original some ou apareça sem registro (0 defeitos nos 16 PDFs). Eles
**não** medem se o recorte de uma figura complexa ou a posição de uma figura lateral são as que o autor do documento queria:
isso é a inspeção das folhas de contato.

## Página da saída

- Sem modelo, o Word e o PDF saem em **A4 com margens de 2 cm** (1 ou 2 colunas); com modelo, a página é a do modelo, que não é alterada.

## Títulos numerados e gabarito (PDF)

- Um título de seção **numerado** ("1. Plano cartesiano e ponto"), em fonte de título maior que a do corpo, curto, sem pontuação
  final e que não é seguido de alternativas, é seção, e não o exercício 1; a numeração dos exercícios fica como está. Um título
  numerado em fonte do tamanho do corpo (um marcador em negrito) continua sendo exercício.
- Tudo depois de um título "Gabarito" ou "Respostas" é solução, até o fim do documento; os subtítulos do gabarito ("8 · Problemas")
  não devolvem o tipo a enunciado. Uma solução cujo número não tem exercício correspondente continua solução, com aviso.
- O gabarito em colunas sai na ordem em que o PDF desenha: se o diagramador desenha a coluna da esquerda inteira e depois a da
  direita, a ordem é essa; um PDF que desenha linha por linha (esquerda, direita, esquerda...) não é reordenado em colunas.
- Medido: Geometria Analítica 49 enunciados + 49 soluções + 17 seções (eram 62 + 44 + 9); Geometria Euclidiana 35 + 35 + 12 (eram 41 + 35 + 6);
  os outros 15 PDFs de validação não mudam.

## Respostas sob cada questão, numeração interna e alternativas em fileira

- **"Resposta:" repetido sob cada questão** (bancos de questões exportados para PDF): se o mesmo título de resposta aparece 3 vezes ou mais, um título de resposta seguido do
  número que continua a lista de enunciados não abre um gabarito (o gabarito de verdade aparece uma vez e recomeça a numeração). Um número solto no meio da resposta
  ("3150." de uma conta) fica como solução e a decisão espera pelo número seguinte. Um documento com um título único e numeração que continua (a saída em Word do próprio
  programa) segue como gabarito.
- **Numeração dentro de um exercício aberto** (subitens "1) 2) 3)", passos "1. 2. 3.", proposições 01, 02, 08...): com a lista principal em curso (3 números seguidos), uma lista
  que recomeça em 1 ou 2, cresce (2 a 20 itens) e é seguida do número seguinte ao do exercício aberto, sem título de seção entre elas, fica dentro do exercício. Fora da regra: questões
  fora de ordem (61, 62 depois da 63), listas separadas por título, gabaritos e **passos de teoria antes da lista de questões** (o guia de Isomeria lê 15 itens para 10 esperados).
- **Alternativas em fileira no PDF**: uma linha que traz os dois rótulos seguintes de uma lista já aberta ("b) … c) … d) …", ou "cm c) cm d) cm e) cm" depois de figuras) é dividida.
  Alternativas que são uma tabela recortada como figura (o "a)" fica dentro da figura) não são lidas.
- Ainda não cobertos: caixas de texto flutuantes com a âncora fora de ordem, marcadores em formato variante ("1°)", "Questão - 1"), espaço não separável
  junto do rótulo de alternativa, cabeçalho de disciplina antes de um texto-base.

## Numeração automática e tabelas do Word

- **Numeração só pelo estilo**: um estilo com `w:numPr` (inclusive por `w:basedOn`) ou apontado só pelo nível da lista (`w:lvl/w:pStyle`) numera os parágrafos, com níveis e reinícios por `w:startOverride`.
  O rótulo numérico simples de um **título numerado** ("1.", "2)") não é escrito no texto: um título é seção, não o exercício 1; "1.1", "1.1.1" (capítulo.item) continuam, porque a cadeia "1.1, 1.2..." é lida como numeração de exercícios. Não há documento real do corpus com numeração só de estilo comum, nem com
  o vínculo só pelo nível: a prova é sintética (DOCX construídos por código); nenhum documento real muda de leitura (uma apostila de 298 páginas mudaria com a regra para "1.1", mas 17 das 30 amostras novas eram linhas de gabarito, e ela foi restringida).
- **Gabarito em linhas curtas não separado**: em apostilas em que o gabarito vem como linhas curtas "N) X" e o documento não o separa como solução (sem título de gabarito reconhecido), essas linhas são lidas como enunciados. No caso medido, um documento, eram cerca de um terço dos enunciados lidos.
- **Tabelas**: o texto de uma tabela entra linearizado (célula a célula, na ordem do arquivo) e o exercício leva o aviso de ordem e confiança média. Nos 73 documentos com tabela de leiaute, de
  alternativas ou de gabarito, 67 saem iguais no DOCX e no PDF; os 6 restantes divergem por outras causas (apostilas grandes, caixas de texto, número de questão que a conversão para PDF perdeu),
  não pela tabela. Não há classe de tabela com dano que passe das regras de generalização, e nenhum documento tem a tabela de gabarito no formato "Questão 1 | Item correto: D".

## Marcadores, gabarito e releitura (medição no corpus sintético)

- **Marcadores `Q1.` e `(1)`** valem como exercício só em **sequência crescente** (1, 2, 3...; um 1 recomeça a conta), com **texto na mesma linha** e sem `=` depois, e a
  sequência é recusada se tem várias sublistas dentro de exercícios comuns (3 itens por exercício). Um "(1)" sozinho na linha é número de equação. Um número no começo de uma
  linha cuja anterior termina em operador ou relação ("0 ≤ x ≤" / "11.") é operando, não exercício (T11 do corpus: F1 de exercícios 0 → 1).
- **`N)`** exige texto na mesma linha: um "3)" sozinho (o fim de uma fração) não abre exercício. Um "N." sozinho na linha **continua valendo** (o marcador do SAS vem assim,
  "01."), então o fim de fração "3." ainda vira exercício: a releitura do Word da Geometria Euclidiana tem 36 enunciados (esperado 35). Rótulos de alternativa vão de A a F.
- **Tipo da lista pelo título inteiro**: uma palavra de solução (gabarito, resposta(s), resolução, solução(ões), comentado/a) em qualquer posição de um título abre soluções;
  "Exercícios" e "Questões" só pela palavra final. Um título com ":" ("Resposta: C", a linha de resposta de cada item) só vale pela palavra final.
- **"Resolução:" / "Solução:" no começo de uma linha, no meio de um enunciado**, vira a solução do exercício (mesmo número, tipo solução, desmarcada por padrão) e sai do texto do
  exercício. Na lista de questões selecionadas, 57 / 0 / 0 virou 57 / 27 / 0: as 27 resoluções saíram dos enunciados e estão nas soluções e no JSON.
- **Formatos de resposta de gabarito** sem marcador comum: "1-D:", "1-B •", "1-B |", "Seção 1 - Questão 1:" e "1 d)" / "3 A ..." são soluções, **só depois do título do gabarito** e em
  sequência (1, 2, 3...). Ainda não cobertos: o gabarito em tabela com "Questão 1 | Item correto: D" quando a linha não começa pelo número e a "Resolução:" colada ao título.
- **Título da prova quebrado em vários parágrafos**: o fim do título que fecha um parêntese aberto antes ("EF)", "FUNÇÕES) (8º Ano EF)") fica no preâmbulo. Um fragmento sem parêntese
  desbalanceado ("ANALÍTICA (1º Ano EM)", "– AVALIAÇÃO BIMESTRAL DE...") ainda pode virar seção extra (T16, T28, T11 e T31 do corpus): juntar os blocos de título colados na extração fez
  o título inteiro virar a "seção" do primeiro exercício em todo PDF com cabeçalho corrente, e foi revertido.
- **Releitura do Word gerado**: o título de seção sai com o estilo `Provarq Section Title` (antes era `Exercise Formatter Section Title`), e só esses dois nomes são título para o leitor de DOCX; assim 49 / 49 / 17 volta como 49 / 49 / 17.
  A releitura do **PDF** gerado pelo LibreOffice não recupera as seções (o título sai na fonte do corpo).
- **Símbolo de grau**: o "◦" (U+25E6) do LaTeX colado a um número sai como "°" no Word e no PDF; o JSON guarda o original. Um "◦" sem número antes não é trocado.
- **Confiança**: com os marcadores e o gabarito lidos, no corpus sintético (train e val) a alta tem 1.633 itens, a média 443 e a baixa 234, **todos corretos**: média e baixa estão fora
  das faixas da meta (80–95% e < 80%) por serem conservadoras demais, e não foram forçadas. Detalhe em `experiments/medicao/calibracao.md`.

## Numeração capítulo.item, listas e o que ficou de fora

- **Numeração `capítulo.item`** ("1.1", "1.2"... "9.4"): vale como exercício em sequência de 4 itens ou mais; os marcadores comuns dentro dela (os passos "1. 8 ÷ 5") são parte
  dos itens, e valem como sequência só se não a dominam (4 vezes mais). Um título de capítulo ("1 As quatro operações", número sem ponto) é seção. Matemática Básica: 1 / 0 / 0 → 49 / 49 / 9.
- **Título plano grande** (uma linha, curta, sem pontuação final, em fonte maior e **sem nenhum trecho em negrito**) é título: C5-TEORIA passou de 7 exercícios falsos para 0 e 7 seções.
  O negrito misto ("Gabarito" em negrito + texto comum) continua não sendo título.
- **Primeira linha em negrito de palavras de seção** ("RESOLUÇÕES") num bloco com uma nota sob ela é um parágrafo-título à parte (lista de questões: 57 / 27 → 27 / 27).
- **Marcador fraco dentro de uma sequência longa forte**: um "2. Calcular o tempo" no meio de "QUESTÃO 1" a "QUESTÃO 27" (5 itens ou mais) não é exercício. Só vale para marcador fraco dentro
  de sequência de "Questão N" / "Exercício N"; valores de alternativa sozinhos na linha ("5.") no Simulado ENEM também não são exercício (18 → 15).
- **Não corrigido (sem regra geral e segura)**:
  - **Isomeria**: 15 exercícios em vez de 10 (os 5 passos numerados da teoria, "1. Descarte...", antes da sequência "Questão 1"). Descartar marcadores fracos antes de uma sequência forte
    derrubou seções do corpus sintético e foi revertido. As 10 soluções ("N x)") agora são lidas.
  - **SAS 7º ano** (gold confirmado: 50 números distintos, 55 itens impressos, 0 soluções, 9 seções): as questões 21 a 25 saem em Inglês e em Espanhol (o aluno escolhe uma língua) e
    o programa lê os 55. **Decisão de projeto**, não divergência: preservar as duas línguas é coerente com o invariante de zero perda. A seção que falta é "Língua Portuguesa – Questões
    de 01 a 10" (p.2): entre o título e a questão 01 há um texto-base de seis parágrafos, e o título de seção do preâmbulo só é reconhecido quando é o último parágrafo antes do 1º exercício
    (`_title_before_first_exercise`); sem regra nova nesta rodada (os 17 PDFs estão congelados).
  - **Geometria Euclidiana**: a seção "Exercícios teóricos" da página 1 não é detectada (12 vs 13 contando os títulos auxiliares); a releitura do Word tem 36 enunciados (um "N." isolado).
  - **Slides PIC-AP** (C5E1, C5E2, C6E1, C6E2): fora de escopo da beta 2; os exercícios distintos ("Ver solução" / "Ver enunciado") não são lidos como no gabarito (29 a 49 exercícios, 0 soluções)
    e não entram em nenhuma média.
  - **PDF só de imagem** (Cartão de Confirmação): sem OCR, a leitura recusa o arquivo com mensagem em português.

## Árbitro de blocos: cobertura, erros confiantes e calibração

Números em `experiments/medicao/cobertura_arbitro.md` e `experiments/medicao/comparacao_arbitros.md`; os blocos errados conhecidos dos PDFs reais, em `docs/gold_blocos_reais.csv` (6 blocos, rótulo certo escrito à mão).

- **Cobertura** (train e val): todos os 25 erros de rótulo de bloco (18 seções lidas pela fonte maior que são fragmento do título da prova, em T11, T16, T22, T28 e T31, e 7 títulos grandes que a leitura recusou e eram seção, em T08) caem
  em blocos que o árbitro vê (confiança baixa pela política de consulta); nenhum erro de rótulo em blocos de confiança alta. **Nos PDFs reais, 4 dos 6 blocos errados chegam ao árbitro** (3 passos da Isomeria em confiança média e o cabeçalho
  "Língua Portuguesa – Questões de 01 a 10" do SAS 7º como título recusado); 2 passos da Isomeria ficam em confiança **alta**.
- **Erros confiantes (alta), sem regra nova** (os 17 PDFs estão congelados): os passos numerados da teoria da Isomeria, "1. Em cada C da dupla, o ligante..." (p.3) e "1. Descarte os carbonos de dupla ou tripla." (p.4). O que os distinguiria dos exercícios
  de verdade: (1) o estilo do marcador ("N." simples) difere do estilo dominante do documento ("Questão N", sequência 1 a 10 mais tarde), e cada um é uma sequência curta (2 e 3 itens) que recomeça em 1 em outra página, enquanto só a
  "Questão N" forma uma sequência longa; (2) eles vêm antes do primeiro item do estilo dominante e **sem alternativas**, enquanto os exercícios de verdade têm A a E; (3) o texto é uma instrução de roteiro ("Descarte...", "Compare...") dentro de uma seção
  de teoria. Os sinais 1 e 2 são estruturais (uma regra cuidadosa os pegaria, e foi tentada antes: derrubou seções do corpus sintético); o 3 é de leitura, o tipo de decisão que um modelo pode tomar.
- **Os blocos de confiança média e baixa dos exercícios não discriminam** hoje: no corpus sintético os 262 + 181 + 234 = 677 exercícios e soluções de confiança média e baixa estão 100% corretos (e a alta, também), porque não há erro de rótulo de exercício no
  corpus. Nos reais a média não separa melhor: na Isomeria, 3 dos 9 exercícios de confiança média estão errados (33%) e 2 dos 6 de alta também (33%). A causa: `Exercise.confidence` mistura dois eixos, a **dúvida de leitura** (subscrito inferido pela geometria, figura
  vetorial recortada, caractere não mapeado: o que rebaixou os 3 passos e quase todas as questões da Isomeria) e a **dúvida de estrutura** (numeração que regride, solução sem exercício, estilo de marcador minoritário).
- **Calibração proposta, sem aplicar:** (a) separar os dois eixos em `Exercise.issues`/`confidence` (ou nas consultas do árbitro), e consultar o árbitro só pela dúvida de estrutura; os avisos de leitura continuam rebaixando a confiança para o professor, mas não gastam uma consulta;
  (b) acrescentar à dúvida de estrutura o estilo de marcador minoritário em sequência curta, num documento com uma sequência longa de outro estilo (o sinal 1 acima), que passaria os 2 passos de confiança alta da Isomeria para média; (c) manter a confiança das seções pela base da leitura
  (`CONFIANCA_DA_BASE`): ela discrimina (nas seções, 18 de 91 de confiança baixa estão erradas e nenhuma de média ou alta). **Justificativa para não aplicar agora:** o corpus sintético não tem erro de rótulo de exercício, então qualquer limiar ajustado nele não se sustentaria,
  e os 17 PDFs reais estão congelados; os dados para calibrar são os da medição com o modelo real (mais o gabarito por bloco nos reais).
- **Custo de consulta nos reais:** com a política atual há 751 consultas dentro do teto de 120 por documento nos 17 PDFs e 1.564 além dele (quase todas de `titulo_recusado` do edital, que tem 1.684 títulos grandes que a leitura recusa). O teto corta primeiro os títulos recusados.
- **Omissões que o árbitro nunca vê:** seção do gabarito que a leitura não leu e que nem é um título grande candidato (train e val: ver a tabela de omissões em `cobertura_arbitro.md`). O árbitro só troca o rótulo de blocos que a leitura já separou: não cria
  marcador onde não há (um parágrafo sem número não vira exercício) nem junta títulos quebrados.


## Gold dos reais, assistente local e eixo de estrutura

- **Gold de uma pessoa só.** O esperado de `gold_real.csv` foi conferido à mão pela estrutura dos PDFs, sem usar a saída do parser, mas por **uma pessoa só**, sem segunda conferência (a coluna `origem` diz quando). A **origem do 49/49 da Geometria Analítica não foi registrada**
  (já estava no gold). Com a conferência de 8/11 (Isomeria 10/10, Geometria Euclidiana 35/35 e 13 seções com auxiliares, C5-TEORIA 0/0/7, mais o SAS 7º) o status `ok` cobre 11 PDFs e **conferem 8 de 11** (o "7 de 8" do relatório anterior contava
  só 8 PDFs e deixava de fora os `a_confirmar`). Os três que divergem são divergências do **parser**, não do gold: Isomeria, SAS 7º (8 seções em 9) e Euclidiana (12 seções em 13, falta "Exercícios teóricos").
- **Isomeria: gold 10/10, parser em 15/10.** As 10 Questões (p.7) e as 10 soluções do Gabarito comentado (p.8) são o gold; os 5 exercícios a mais são os passos numerados da teoria das p.3 e p.4 (2 + 3), lidos como questões. As 10 soluções o parser já lê
  (um pedido antigo dizia 0, o que estava desatualizado). Seções do guia em aberto no gold (6 pela convenção de títulos numerados, mas o guia tem subtítulos grandes).
- **Exceção do teste de arquitetura.** Só dois módulos iniciam processos: `output/pdf_writer.py` (o conversor do PDF) e `pipeline/llm.py` (o motor do intérprete de pedidos: o `llama-server` em 127.0.0.1, que encerra só o filho que iniciou). Qualquer outro módulo que importe `subprocess` reprova `tests/unit/test_gui_architecture.py`.
- **O árbitro de blocos foi retirado do produto.** Era um modelo de linguagem local, em arquivo do usuário, que escolhia o rótulo de blocos que o leitor de PDF marcava com dúvida (opção `--assistente` da linha de comando e caixa "Assistente local" da janela). Foi avaliado de ponta a ponta e **não foi integrado**: nos 199 casos reais rotulados ele acertou 71% contra 94% do parser (corrige 4 e estraga 49). Não há mais opção para ele, e o pacote nunca levou modelo nem servidor. O código e as medições estão em `experiments/arbitro_llm/` (veja o `README.md` de lá). O **intérprete de pedidos** (`pipeline/interprete.py` e `LLMInterpreter`, em `pipeline/llm.py`) continua como biblioteca: ainda não está ligado à janela nem à linha de comando.
- **Eixo de estrutura (informativo).** `experiments/arbitro_llm/structure_axis.py` (medição, fora do produto) separa a confiança de um exercício em leitura e estrutura (sinais: `numeracao`, `estilo_minoritario`, `sem_alternativas`, `texto_de_instrucao`) e vai na exportação de casos; **não** muda `Exercise.confidence` nem quem o árbitro consulta. Nos reais com gabarito
  são só 15 exercícios de um PDF (a Isomeria): os 5 errados caem em "baixa" e nenhum certo, o que é **insuficiente para concluir**, porque os sinais foram propostos olhando justamente esse PDF. Em train e val, 15% e 28% dos exercícios certos ficam em "média" (quase tudo pelo sinal `numeracao`, que já existia).
- **Folha de rotulagem real.** `tools/gerar_folha_rotulagem.py` sorteia 200 casos dos reais (150 de confiança média ou baixa e 50 de alta; semente fixa; antes de qualquer saída de modelo) e `tools/importar_gold_blocos.py` acrescenta os rótulos de quem rotulou a `docs/gold_blocos_reais.csv`, registrando quem e quando
  (`docs/gold_blocos_reais.md`). Esses rótulos são **só de avaliação**: nunca entram em treino, calibração nem regra do parser. A folha é CSV (UTF-8 com BOM, separador `;`), porque não há biblioteca de planilha instalada: a legenda é um segundo CSV, não uma aba.

## O árbitro de blocos com um modelo de linguagem: avaliado e não integrado

Números em `experiments/medicao/llm_medicao.md` (train e val), `llm_reais.md` (reais), `llm_sanidade.md`. **O árbitro não foi integrado ao produto: o critério de aceite (dano 0 em train e val, nenhum F1 menor, zero_perda 0) não fecha, e nos reais o modelo piora o resultado.**

- **O val sintético está saturado.** Um TF-IDF de caracteres acerta 100% dos papéis nele, e o LLM, no val, só ganha nas seções (7 correções, 0 danos com τ = 0,5; exercícios e soluções já estão em 1,0000 sem LLM). O LLM concorda com o parser em todas as decisões de exercício e de solução do sintético. O que o val mede é o caminho técnico, não a qualidade em provas reais.
- **O modelo não tem atributos de layout.** O formato do prompt é v1 (texto e contexto, sem fonte, negrito, posição ou página); o parser tem esses atributos e o modelo não os vê. Os blocos do parser (parágrafos da leitura de PDF, sem cabeçalho e rodapé) também não são os blocos do GT sintético em que ele treinou.
- **O LLM não superou o TF-IDF no mesmo volume de dados.** No teste de estilo da sessão de treino o 1,5B ficou em 0,970 contra 0,972 entre candidatos (0,869 contra 0,934 nos 17 papéis). Nesta medição, no val, os dois fazem as mesmas 7 correções com dano 0 em τ = 0,5; no train o TF-IDF corrige 11 e não estraga nenhuma, contra 18 correções e 1 dano do LLM; nos reais o TF-IDF estraga 4 e o LLM 47. A pergunta "o LLM faz algo que um TF-IDF não faz?" não tem resposta positiva aqui, e o TF-IDF custa ~3 ms por decisão (Python puro, mediana de 2,8 ms) contra ~1,3 s.
- **Os τ.** A regra (só val, mais correções com dano 0 e nenhum F1 menor, empate no maior limiar) deu τ = 0,5, o piso da grade, porque as correções do template T31 (do val) têm confiança baixa (0,52 a 0,59). No train, o mesmo τ estraga 1 troca (confiança 0,69); com τ ≥ 0,7 o dano no train é 0. Com val de 255 decisões e 7 erros, o val sozinho escolhe mal o τ: fica registrado, sem trocar a regra depois de ver os números.
- **Rótulos reais: assistente de IA com revisão parcial do autor.** Os 199 casos da folha decididos de `docs/gold_blocos_reais.csv` têm o rótulo final do autor (Thiago) nos 49 que ele revisou em 14/11/2026 (das 50 revisões: as divergências, os `nao_sei` do assistente e 30 sorteados; o R004 saiu da avaliação; dois deles, R191 e R009, o autor corrigiu depois para `secao`) e o do assistente de IA, com revisão visual dos PDFs, nos outros 150, que ele não revisou. A concordância assistente × autor nos 30 sorteados, na revisão independente, é de 26 (87%; Wilson 70–95%; kappa 0,80; com a correção posterior do R191 seriam 27, mas ela não é independente), e as discordâncias estão na fronteira entre seção, preâmbulo e continuação (`experiments/medicao/concordancia_gold.md`). O parser diverge do rótulo final em 12 casos no grupo (18 no rótulo exato; 19 antes das correções do autor), nenhum em confiança alta, e a maior parte está nos blocos com cara de título: as contagens de correção e dano são pequenas, e o que os números sustentam é só "nos reais o LLM contradiz o parser, que estava certo, em 49 casos" (`experiments/medicao/llm_reais_estatisticas.md`).
- **O train é inflado para o LLM** (e para o TF-IDF): eles treinaram nos templates T01 a T28. Vale o val (T29 a T34, independente do treino, mas saturado) e os reais.
- **Confiança do LLM.** Calculada de duas formas e registradas as duas: `pre` (produto das probabilidades dos tokens decisivos, antes da gramática, do servidor) e `renorm` (renormalizada sobre os candidatos pela log-verossimilhança de cada um, `pontuar_candidatos`, em `experiments/arbitro_llm/llm_arbitro.py`, ~0,7 s a mais por decisão e só na medição). As duas dão resultados quase iguais no sintético. Nos reais o LLM erra com confiança alta: das 22 trocas propostas com 0,9 ou mais, o humano confirma 1.
- **Tempo.** Latência real (Q4_K_M, CPU, WSL): ~1,2 a 1,4 s por decisão; por documento sintético, média de 7 a 8 s (p95 de 14 a 15 s); nos reais, média de 54 s e máximo de 127 s com o teto de 120 consultas; subida do servidor de 10 a 19 s, **só na primeira consulta**. O Q8_0 não foi medido de ponta a ponta (a repetição do val com o Q8_0 só valeria se o Q4 não tivesse dano 0 no val, e teve).
- **Eixo de estrutura com todos os exercícios rotulados** (92 exercícios, 87 certos e 5 passos de teoria errados): estrutura alta 79 certos e 0 errados; média 8 certos e 0 errados; baixa 0 certos e 5 errados. Consultar por estrutura média ou baixa custaria 8 de 87 certos (9%) e não deixaria erro confiante entre os 5 errados (que são todos da Isomeria, o PDF em que os sinais foram propostos). Ainda **insuficiente para concluir**: um PDF só tem os erros.
