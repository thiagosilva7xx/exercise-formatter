# Casos do árbitro de blocos (JSONL)

`tools/exportar_casos_ambiguos.py` escreve, fora do repositório (padrão `<DADOS>\corpus\casos_ambiguos`, porque tem texto de provas), um arquivo por origem:

| arquivo | origem | uso |
| --- | --- | --- |
| `casos_train.jsonl` | `train` do corpus sintético | **o único que pode treinar** |
| `casos_val.jsonl` | `val` do corpus sintético | só avaliação e ajuste do limiar |
| `casos_reais.jsonl` | os 17 PDFs reais | só avaliação; **nunca treino** (são provas de terceiros) |
| `contagens.md` | | contagem por origem, por rótulo do parser, do gabarito e por papel |

O conjunto `test` do corpus não é lido. A semente (`--semente`, padrão 0) fixa a amostra de confiança alta.

## O que entra

- Todos os blocos de confiança **média** e **baixa** (os que chegam ao árbitro, ver `src/exercise_formatter/pipeline/arbitro.py`).
- Uma amostra de blocos de confiança **alta**, `--alta-por-ambiguo` por bloco ambíguo (3 ou mais; no máximo os que o documento tem), marcada com
  `"amostra_alta": true`, para o treino não ver só os casos difíceis.

## Um caso (uma linha)

```json
{"origem": "train", "documento": "train_0016_T16", "id": "secao@527", "ponto": "secao", "confianca": "baixa", "amostra_alta": false,
 "pedido": {"texto": "...", "contexto_antes": ["..."], "contexto_depois": ["..."], "rotulo_atual": "secao",
            "permitidos": ["secao", "titulo_do_documento", "preambulo", "continuacao"],
            "layout": {"pagina": 1, "titulo": true, "fonte_maior": true, "negrito": true, "primeiro_da_pagina": false, "posicao_no_documento": 0.03}},
 "rotulo_parser": "secao", "papel_gt": "cover", "rotulo_gold": "titulo_do_documento", "gold_conhecido": true, "decisao_gold": "titulo_do_documento"}
```

- `pedido` é o que o árbitro recebe (`Pedido`), sem o `id` e o `inicio`. `ponto` é o ponto de decisão e define o conjunto fechado de `permitidos`:
  `exercicio` e `solucao` (um exercício lido com dúvida), `secao` (uma seção lida pela numeração ou só pela fonte maior) e `titulo_recusado` (um título grande que o
  parser não tomou por seção). `"manter"` vale sempre, fora de `permitidos`.
- `confianca`: `alta`, `media` ou `baixa`. Seções e títulos grandes não têm confiança própria no modelo do documento: ela vem da base da leitura (palavra de seção = alta,
  numeração ou capítulo = média, só fonte maior = baixa; título grande recusado = baixa).
- `rotulo_parser` é o rótulo interno que o parser deu (igual a `pedido.rotulo_atual`).
- `papel_gt` é o papel do bloco no gabarito (`<id>.gt.json`, um dos 17 papéis; `null` nos reais e quando o bloco não está no gabarito) e `rotulo_gold` o mesmo papel no
  vocabulário interno do árbitro (tabela abaixo). `gold_conhecido` é falso quando não há gabarito do bloco (nos reais, só os de `docs/gold_blocos_reais.csv` têm).
- `decisao_gold` é o que um árbitro certo responderia: `"manter"` (o grupo do rótulo do parser é o do certo) ou o rótulo certo, se ele está em `permitidos`.
  Dois rótulos são do mesmo **grupo** quando dizem a mesma coisa para a leitura: `exercicio` (E), `solucao` (S), `secao` (T) ou "não abre nada" (X: `passo_de_teoria`,
  `continuacao`, `preambulo`, `titulo_do_documento`).
- `layout`: as características de layout que o parser **já guarda** por parágrafo: `pagina`, `titulo` (o extrator o viu como título), `fonte_maior` (pelo menos 1,15 vez a do corpo),
  `negrito`, `primeiro_da_pagina` e `posicao_no_documento` (0 a 1, no texto corrido). **Não existem** (o parser não guarda): tamanho absoluto da fonte, recuo, coluna e posição na página.

## Equivalência entre os dois vocabulários

| papel do gabarito (GT) | rótulo interno do árbitro | grupo |
| --- | --- | --- |
| `exercise_start` | `exercicio` | E |
| `solution_start` | `solucao` | S |
| `section_title`, `subject_heading`, `answer_key_heading`, `answer_key_subheading` | `secao` | T |
| `cover` | `titulo_do_documento` | X |
| `section_body`, `shared_text`, `exercise_continuation`, `solution_continuation`, `alternative`, `figure_caption` | `continuacao` | X |
| `header`, `footer`, `page_number`, `noise` | `preambulo` | X |

`passo_de_teoria` (um passo numerado de uma explicação, lido como exercício) não tem papel no GT sintético: só existe nos PDFs reais (`gold_blocos_reais.csv`).
A tabela está em código em `experiments/medicao/arbitros.py` (`ROLE_TO_LABEL`).

## Eixos da confiança (etapa 7A)

Cada caso de exercício ou solução traz `eixos`: `{"leitura": "alta|media", "estrutura": "alta|media|baixa", "sinais_estrutura": [...]}` (`null` nos casos de seção e de título). É **só informação**: `confianca` (a de sempre) e o critério de consulta
do árbitro não mudaram. A **leitura** é "media" se o exercício tem algum aviso de leitura (subscrito inferido, figura recortada, caractere não mapeado...); a **estrutura** conta os sinais de que o bloco pode nem ser um exercício:
`numeracao` (os avisos de numeração que o parser já dá), `estilo_minoritario` (marcador de um estilo diferente do dominante, em sequência curta), `sem_alternativas` (num documento em que a maioria tem) e `texto_de_instrucao` (começa
por um verbo de roteiro, sem pergunta nem alternativas): nenhum sinal é "alta", um é "media", dois ou mais "baixa". Ver `experiments/arbitro_llm/structure_axis.py` e `experiments/medicao/eixo_estrutura.md`.
