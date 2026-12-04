# Formato do gabarito (ground truth) das provas sintéticas

Cada PDF sintético `<id>.pdf` vem com um `<id>.gt.json` ao lado, na mesma pasta. O gerador de provas e o harness de medição
(`experiments/medicao/medir.py`) usam este contrato; ele não muda sem subir `schema`.

```json
{
  "schema": 1,
  "id": "t03_s0042",
  "template_id": "t03",
  "seed": 42,
  "page_size": [595.3, 841.9],
  "columns": 1,
  "features": ["sections_numbered", "answer_key_two_columns", "alternatives_grid"],
  "sections":  [{"number": "1", "title": "Plano cartesiano e ponto", "has_explanation": true, "page": 1}],
  "exercises": [{"number": "1", "section": "1", "page": 1, "first_text": "Localize no plano e diga em que quadrante", "n_alternatives": 0, "has_figure": false}],
  "solutions": [{"number": "1", "page": 9, "first_text": "1º quadrante; 2º; 3º"}],
  "blocks":    [{"role": "exercise_start", "number": "1", "page": 1, "text": "1. Localize no plano e diga em que quadrante"}]
}
```

## Campos

- `schema`: versão do contrato (inteiro, hoje `1`). `id`: nome do par (sem extensão); `template_id`: o modelo de diagramação
  que gerou a prova; `seed`: a semente do gerador (reproduz o par). `page_size`: largura e altura da página, em pontos.
  `columns`: colunas do corpo (1 ou 2). `features`: marcas livres (lista de strings) do que a prova tem de difícil; o harness
  agrega o resultado por marca.
- `sections`: um item por título de seção, na ordem do documento. `number` é o número **do título** ("1" em "1. Título"; `""` se
  não tem), `title` o texto sem o número, `has_explanation` se há caixa de explicação antes dos exercícios, `page` a página de 1.
- `exercises`: os **enunciados**, na ordem do documento. `number` é o número impresso (string), `section` o `number` da seção
  em que está (`""` se nenhuma), `n_alternatives` quantas alternativas tem (0 se é aberta), `has_figure` se tem figura.
- `solutions`: as respostas do gabarito, uma por item, com o `number` do exercício que respondem. Não são exercícios.
- `first_text`: os primeiros ~80 caracteres do texto do item, **idênticos aos do PDF** (sem o marcador do número, com a mesma
  pontuação e os mesmos espaços); é com ele, e com `number`, que o harness casa o item extraído com o esperado.
- `blocks`: todos os blocos de texto da prova **em ordem de leitura** (esquerda inteira antes da direita, em 2 colunas), um por
  parágrafo visual; `text` é o texto do bloco como está no PDF; `number` só nos papéis que têm número (`""` nos outros).

## Papéis de `blocks[].role`

`cover` (texto da capa), `header` e `footer` (repetidos em toda página), `page_number`, `section_title` ("1. Título"),
`section_body` (a explicação da seção), `subject_heading` (título de disciplina: "Matemática – Questões de 11 a 20"),
`shared_text` (texto-base de várias questões), `exercise_start` (a linha que abre o enunciado, com o marcador),
`exercise_continuation` (o resto do enunciado), `alternative` (uma alternativa, com `number` do exercício),
`figure_caption` (legenda, fonte ou crédito de figura), `solution_start` e `solution_continuation` (a resposta no gabarito),
`answer_key_heading` ("Gabarito"), `answer_key_subheading` ("1 · Título" dentro do gabarito) e `noise` (o que não deve virar
item: marca d'água, rodapé solto, rótulo de figura).

## Regras

1. Um texto aparece em **um** papel só. O que o programa descarta de propósito (cabeçalho, rodapé, número de página) tem papel
   próprio, e o harness não o conta como erro quando some.
2. `exercises`, `solutions` e `sections` listam o que o programa **deveria** devolver; `blocks` diz de onde vem cada texto.
3. Números e `first_text` são strings; página conta de 1; nada é opcional (use `""`, `[]`, `0` ou `false`).
