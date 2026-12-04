# Changelog

Só o que o histórico git sustenta. O diário detalhado de cada validação continua dentro do manual (`docs/manual-completo.md`): ele está **entremeado** nas seções de cada recurso, e não dá para separá-lo sem perder o contexto, então não foi movido para cá.

## Não lançado (ramo `feat/medicao`, desde a 1.0.0b1, 2 a 13 de novembro de 2026)

**Leitura de PDF e parser** (as contagens dos 17 PDFs reais são a guarda: nenhuma regra nova a partir deles)
- Numeração `capítulo.item` (1.1, 1.2... 9.4) reconhecida em sequência e título de capítulo como seção (Matemática Básica: 1/0/0 para 49/49/9).
- Título de uma linha em fonte maior, sem negrito, é seção (C5-TEORIA: 7 exercícios falsos para 0).
- Respostas de gabarito sem marcador comum ("1-D:", "1-B •", "1-B |", "Seção N - Questão M:", "N x)") são soluções, só depois do título do gabarito e em sequência.
- "RESOLUÇÕES" (negrito na 1ª linha de um bloco, com a nota embaixo) abre as soluções; passos "2. Calcular..." dentro de uma sequência longa "QUESTÃO N" não são exercícios; número depois de uma linha que termina em operador ("0 ≤ x ≤" / "11.") não é exercício; título com mais ")" do que "(" é o fim de um título quebrado, não seção.
- O preâmbulo termina na primeira seção que existe de fato (achado pelo teste de propriedade com um árbitro aleatório).

**O assistente-árbitro foi retirado do produto**
- O árbitro de blocos (um modelo de linguagem local que escolhia o rótulo de blocos duvidosos do PDF) foi avaliado e **não foi integrado**: nos 199 casos reais rotulados acertou 71% contra 94% do parser (corrige 4, estraga 49) e o critério de aceite não fechou. Saíram a opção `--assistente`, a caixa "Assistente local" da janela, os ganchos no leitor e no `pipeline`, e o campo `ExerciseDocument.arbiter`; a leitura padrão não mudou (contagens dos 17 PDFs reais idênticas).
- Ficam: o **intérprete de pedidos** (registro fechado, validador estrito, execução só com confirmação) e o motor de inferência local (`pipeline/llm.py`), como biblioteca: a janela e a linha de comando não os usam, e o executável não os inclui. O código e as medições do árbitro estão em `experiments/arbitro_llm/` (o `README.md` de lá diz como reproduzir).

**Medição e dados**
- Harness (`experiments/medicao/`), gold dos PDFs reais (conferem 8 de 11), gold de blocos (200 casos da folha: 199 decididos, rótulos do assistente de IA e, em 50 deles, do autor, revisão de 14/11/2026; numa revisão posterior o autor corrigiu dois, R191 e R009, para `secao`, e os acertos com τ = 0,5 ficaram iguais: parser 187, LLM 142 e TF-IDF 183 de 199), folha de rotulagem, medição de tempo, eixo de estrutura da confiança (informativo).

**Proteção do repositório e limpeza (novembro de 2026)**
- Backup em bundle, auditoria de publicação do histórico, README curto e manual em `docs/manual-completo.md`, com cinco contradições do texto corrigidas.

**Leitura de gabaritos e de alternativas, guiada por um corpus de DOCX (14 de novembro de 2026)**
- Um rótulo "Questão N" seguido só da letra da resposta (célula de uma tabela de gabarito, "QUESTÃO 01: A", "[D]" com "Resolução:") é solução, não exercício; a resposta e a resolução ficam num bloco só.
- "Resposta da questão N:" abre a solução N, e "GABARITO N" também quando vem em sequência; a linha "Gabarito" logo antes vira título de seção e deixa de ficar no fim do último enunciado. Depois dela, um bloco que repete o número de um enunciado ainda sem resposta é solução, e a lista do capítulo seguinte volta a ser enunciado.
- Documento só de respostas ("QUESTÃO n (fonte)" seguido de "Resposta"): soluções, sem exercícios.
- Passos numerados dentro de uma resolução e proposições de somatória (01, 02, 04, 08) não são exercícios.
- Rótulo de alternativa sozinho na linha (tabela de alternativas) vale quando completa a sequência A, B, C...; no PDF, linha que abre com rótulo de alternativa não é rótulo de figura.
- "Questão N" depois de uma linha que termina em operador (um endereço que acaba em "/") volta a ser lida; a regra do operador vale só para marcadores numéricos.
- Medido só em 43 documentos (20 de desenvolvimento, com gabarito de IA; os 20 de reserva não foram abertos e o corpus de 1.307 itens não foi remedido): enunciados, alternativas e soluções iguais ao esperado em 20 de 20 DOCX (antes 15, 18 e 4) e em 20, 17 e 20 dos PDFs (antes 16, 15 e 3). Os 17 PDFs reais não mudam.

**Leitura guiada por um corpus de provas e listas de matemática em Word e PDF (14 de novembro de 2026)**
- Um título "Resposta:" que se repete entre as questões (a resposta de cada uma, logo abaixo dela, comum em bancos de questões exportados para PDF) não abre mais um gabarito: o título de um gabarito aparece uma vez, e a questão seguinte, com o número que continua a lista, volta a ser enunciado. Antes, a primeira resposta passava o resto do documento para soluções. Num documento em que o título se repete, uma variante dele ("[Resposta do ponto de vista da Física]") seguida do número que continua a lista também não abre gabarito, e um número solto no meio da resposta ("3150." de uma conta) não esconde a questão seguinte.
- Numeração que recomeça dentro de um exercício aberto não abre outros exercícios: subitens ("1) 2) 3)"), passos ("1. 2. 3.") e proposições de somatória (01, 02, 08...) repetiam números da lista principal e cada um virava um exercício. Vale quando a lista de dentro recomeça em 1 ou 2, cresce, e a lista principal (já com três números seguidos) volta logo depois no número seguinte, sem nenhum título entre elas; questões fora de ordem (61 e 62 depois da 63) e listas separadas por título continuam contando.
- Alternativas que o PDF juntou na mesma linha e que continuam uma lista já aberta ("a) 24" numa linha e "b) 6√3 c) 18√3 d) 24√3 e) 32√3" na seguinte; "b)" sozinho, figuras e "cm c) cm d) cm e) cm"): com a lista aberta num rótulo, uma linha que traz os dois rótulos seguintes (ou mais), na ordem, passa a ser dividida. Antes, o corte só valia para sequências que começavam em "a)".

**Correções de leitura depois da medição em documentos novos (15 de novembro de 2026)**
- Um ano com ponto sozinho na linha ("2019." depois de "Acesso em 26 ago.", na quebra de linha de uma data de referência) não abre mais um exercício falso, que ficava com as alternativas do item de verdade. Um exercício numerado com esse valor e texto depois do marcador continua valendo.
- Rótulos de alternativa que não eram vistos: um rótulo logo depois de uma imagem ou fórmula no começo da linha ("[imagem]d)", e "Questão N" nessa posição) abre a própria linha, com o objeto ficando no fim da linha de cima; o espaço não separável (U+00A0) depois do rótulo vale como espaço; e um "a)" no fim de uma linha sem pontuação antes ("... é igual a a) 90") conta quando os dois parágrafos seguintes abrem com "b)" e "c)".
- Numeração automática do Word: um estilo cujo nível da lista aponta para ele (`w:lvl/w:pStyle`), sem `w:numPr` no estilo, numera os parágrafos; e o rótulo numérico simples de um título numerado pelo Word ("1.", "2)") deixa de ser escrito no texto (um título é seção, não um exercício; "1.1" capítulo.item, letras e romanos de níveis ligados a um estilo de título continuam). Coberto por testes com DOCX sintéticos; nenhum documento real do corpus muda de leitura.

## 1.0.0b1 (beta), 2 de novembro de 2026 — tag `v1.0.0-beta.1`

Primeira versão marcada como beta: lê PDF com texto selecionável (não escaneado), DOCX e TXT; exporta JSON, Word e PDF; interface gráfica de quatro abas (Arquivos, Exercícios, Modelo e campos, Exportar) e CLI; modelos de prova do professor; pacote em pasta para Windows (onedir, 525 MiB). Títulos numerados e gabarito em PDF (Geometria Analítica: 49 enunciados, 49 soluções e 8 seções de conteúdo).

## 0.1.0-beta1.5, 24 de outubro de 2026 — tag `v0.1.0-beta1.5`

Estado após a exportação em PDF (1.491 testes, 11 ignorados).
