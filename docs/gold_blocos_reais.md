# gold_blocos_reais.csv: rótulos de bloco dos PDFs reais

`docs/gold_blocos_reais.csv` tem o rótulo certo de blocos de PDFs reais (provas de terceiros: o texto dos PDFs fica fora do repositório). Colunas: `id` (o caso na folha, `R145:exercicio@4841`; vazio nos 6 casos do primeiro lote), `pdf`, `pagina`, `texto_curto` (o começo do bloco), `rotulo_parser`, `rotulo_assistente` (o do assistente de IA), `rotulo_autor` (o do Thiago, vazio se ele não revisou),
`rotulo_final` (o que vale, pela regra abaixo), `rotulo_correto` (igual ao `rotulo_final`; fica porque o código que já lia o gold lê esse nome), `revisado_pelo_autor` (`sim`/`nao`), `data_revisao` (2026-11-14), `ajuste_do_autor`, `origem` (quem rotulou e quando),
`origem_revisao` (o arquivo da revisão) e `uso` (sempre `avaliacao`). Os rótulos são os do árbitro de blocos (`passo_de_teoria`, `exercicio`, `solucao`, `secao`, `titulo_do_documento`, `preambulo`, `continuacao`; ver `tools/README_casos_ambiguos.md`).

**Uso: só avaliação.** Esses rótulos nunca entram em treino, em calibração nem em regra do parser: servem para medir a cobertura e a correção do árbitro e o erro confiante do parser nos reais.

- **Os 6 casos do primeiro lote** (5 passos de teoria da Isomeria e o cabeçalho "Língua Portuguesa – Questões de 01 a 10" do SAS 7º): rótulo escrito à mão a partir da estrutura dos PDFs, por um assistente de inteligência artificial, sem segunda conferência.
- **A folha de rotulagem**: `tools/gerar_folha_rotulagem.py` sorteia 200 casos dos reais (150 de confiança média ou baixa e 50 de alta, em rodízio entre PDF e ponto de decisão, com semente fixa, antes de qualquer saída de modelo) e
  grava uma folha para o Excel; quem rotula preenche `rotulo_humano`; `tools/importar_gold_blocos.py` valida a folha e acrescenta os rótulos aqui, registrando quem rotulou e quando.

## Regra do rótulo final (decidida pelo Thiago em 14/11/2026)

Nos **50 casos que o Thiago revisou** vale o rótulo dele; nos outros 150, o do assistente. Os dois ficam sempre gravados (`rotulo_assistente`, `rotulo_autor`). Normalização: minúsculas, sem acento, "não sei" vira `nao_sei`; um caso `nao_sei` **sai da avaliação**
(fica em `docs/gold_blocos_reais_fora_da_avaliacao.csv`, com os mesmos campos). Cada rótulo foi conferido contra a legenda da folha (`folha_legenda_semente20261108.csv`, coluna `vale_nos_pontos`). Os arquivos da folha em `<DADOS>\corpus\rotulagem` não foram alterados.

- **O que a revisão revisou:** as 14 divergências entre o parser e o assistente, os 6 casos que o assistente deixou `nao_sei` e 30 sorteados entre os que concordavam (semente 20261114). A revisão é independente: o autor não viu o rótulo do assistente, e o arquivo é `<DADOS>\corpus\rotulagem\revisao_thiago.csv` (a chave dos grupos, `revisao_thiago_chave.csv`, numa pasta de trabalho do assistente).
- **Dois ajustes dados pelo autor por escrito, em 14/11/2026, que valem no lugar da coluna dele:** (1) os cinco "QUESTÃO n" (R041, R072, R087, R168, R197, ponto `titulo_recusado`) valem `preambulo` (a coluna dele diz `secao`, mas ele explicou que funcionam "mais como preâmbulo do que como seção de fato"); (2) R098 ("1 Ponto de partida: o que é isomeria?") fica `exercicio`: o autor anotou que não é de fato um exercício, mas decidiu mantê-lo assim. Os dois estão em `ajuste_do_autor`.
- **Duas correções do autor depois da revisão (dadas pelo autor em 14/11/2026), que mudam o próprio `rotulo_autor`:** R191 ("Matemática – Questões de 11 a 20") passa de `preambulo` a `secao`, e R009 ("SANTANA (AP)") passa de `continuacao` a `secao`, igual ao R138 ("MAZAGÃO (AP)"). Entram pelo importador (`AUTHOR_CORRECTIONS` em `tools/importar_gold_blocos.py`), sem alterar `revisao_thiago.csv`; o valor que estava na coluna dele fica em `ajuste_do_autor` e a decisão, em `origem_revisao`. Os dois rótulos valem no ponto de decisão (`secao` vale em `secao` e em `titulo_recusado`). O esperado do `gold_real` não mudou.
- **Sem rótulo válido no ponto de decisão (registrado como está, não forçado):** R098 tem `exercicio`, e no ponto `titulo_recusado` só valem `preambulo`, `continuacao` e `secao`. Nenhum árbitro pode acertá-lo (nem o parser, que deu `preambulo`).
- **Números:** 200 casos da folha, 1 fora da avaliação (R004, o bloco "O" da capa do SAS 7º, que o autor deixou `nao_sei`), **199 decididos** (194 antes; entram os 6 que eram `nao_sei` do assistente, sai o R004), mais os 6 do primeiro lote (escolhidos por serem erros do parser: não entram em taxa nenhuma).

### Convenções que o autor aplicou aos títulos (seção × preâmbulo × título do documento)

Tirado dos 50 casos revisados (trechos de até 80 caracteres); onde o autor não anotou o motivo, está dito:

- **Título curto de parte do documento é `secao`**, inclusive subtítulo de capítulo: "Cadeia fechada (anéis)", "Revisão relâmpago", "Condição na cadeia aberta", "Teoria" (aquecimento) (R112, R199, R180, R079; o parser dava `preambulo`, o assistente `secao`).
- **Subitens e cargos do edital são `secao`**: "CUIDADOR", "PROFESSOR DE FILOSOFIA" (R144, R025); o autor anotou que "essas seções do edital são basicamente subitens das seções". "MAZAGÃO (AP)" e "SANTANA (AP)" são `secao` (R138 e, pela correção do autor, R009; na revisão o R009 estava `continuacao`).
- **O título que abre o documento também é `secao`, e não `titulo_do_documento`**: "LISTA DE EXERCÍCIOS" (MHS, R147: o assistente deu `titulo_do_documento`), "Fenômenos ondulatórios" (aquecimento, R091) e "Geometria euclidiana" (R039: o assistente deu `preambulo`). Quando o bloco abre o conteúdo, o autor o trata como seção.
- **Datas são `preambulo`**: "24/08/2024 a 30/08/2024" (R118, R017; o assistente deu `continuacao`).
- **O cabeçalho de um bloco de provas é `secao`**: "Matemática – Questões de 11 a 20" (R191; o bloco sorteado é do arquivo do SAS 6º ano). Na revisão o autor tinha posto `preambulo`, o que contradizia o gabarito de seções do `gold_real` do SAS 7º (os 9 cabeçalhos "Matéria – Questões de X a Y" como seções); a correção do autor deixa os dois coerentes.
- **"QUESTÃO n" (lista de questões) é `preambulo`** do exercício, não `secao` (ajuste do autor acima).
- **`continuacao`** quando o bloco continua o anterior: "Propriedades: cis e trans são substâncias diferentes" (R177).
- **Uma pergunta para responder de cabeça não é exercício de fato** (R098): ver o ajuste acima.

## Registro de rotulagem

- 2026-11-08 (primeiro lote): 6 casos, rotulados à mão por um assistente de inteligência artificial a partir da estrutura dos PDFs.
- 2026-11-08: 194 caso(s) da folha folha de rotulagem da semente 20261108 rotulados por um assistente de inteligência artificial, com revisão visual dos PDFs (6 nao_sei; 0 já presentes); a revisão do Thiago entrou em 2026-11-14 (ver abaixo).
- 2026-11-14: revisão do autor (revisao_thiago.csv) aplicada: 50 casos revisados, 199 casos da folha decididos, 1 fora da avaliação.
- 2026-11-14: revisão do autor (revisao_thiago.csv) aplicada: 50 casos revisados, 199 casos da folha decididos, 1 fora da avaliação. Correções posteriores do autor aplicadas: R009, R191.
