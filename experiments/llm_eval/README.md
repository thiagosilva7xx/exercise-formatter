# Avaliação: parser atual × LLM local

Compara o parser de `exercise_formatter` (heurísticas/regex) com um LLM
local pequeno (1–3B, via Ollama ou llama.cpp) na tarefa de segmentar um
texto em exercícios e alternativas.

**Fica inteiramente fora do pacote principal**: nenhuma mudança em `src/`,
nenhuma dependência nova em `pyproject.toml`. O que este experimento
precisa de terceiros vai em `requirements.txt`, próprio desta pasta.

## Por que dois conjuntos

`gerar_gabarito.py` tem dois modos, que produzem dois conjuntos de
gabarito separados — nunca misturados na mesma pasta, nunca comparados
como se fossem a mesma coisa:

- **`--modo fixtures` → `gabaritos/` — sanidade.** Os fixtures do projeto
  (`tests/fixtures/`), pequenos, conhecidos, já usados pela suíte de
  testes. O esqueleto vem **preenchido pelo parser atual**: serve para
  conferir rápido se o gerador, o formato do gabarito e a rotulagem fazem
  sentido antes de gastar tempo em documentos de verdade — e, depois,
  também entra na comparação final, porque é onde dá para checar se o LLM
  erra até em casos fáceis.
- **`--modo cego` → `gabaritos_reais/` — a comparação que importa.**
  Provas reais suas. O esqueleto sai **vazio** (`"exercicios": []`), só com
  o texto bruto do documento (`"texto_bruto"`): o parser **nunca roda**
  nesse modo, porque a fronteira de exercício/alternativa que ele
  encontraria contaminaria o gabarito — você estaria, sem perceber,
  rotulando "o que o parser acha", não "o que o documento diz". A
  segmentação em exercícios, aqui, é 100% sua, olhando o documento
  original (não este JSON).

Só o conjunto cego mede alguma coisa de verdade sobre parser×LLM; o de
fixtures é sanidade, não resultado.

**Provas reais nunca entram no repositório.** `gabaritos_reais/` está no
`.gitignore` (o JSON embute o texto da prova inteira); se você preferir
deixar os documentos de entrada dentro do projeto em vez de apontar
`--entrada` para uma pasta externa, use `experiments/llm_eval/entrada_real/`
— também no `.gitignore`. Antes de eu versionar qualquer conteúdo vindo de
uma dessas provas (por exemplo, um exemplo colado num relatório ou num
commit), eu aviso e espero sua confirmação.

## Passo 1 — gabarito (feito)

### Modo fixtures

```bash
python experiments/llm_eval/gerar_gabarito.py              # todos os fixtures
python experiments/llm_eval/gerar_gabarito.py CAMINHO...    # só os indicados
```

Lê os fixtures do projeto com o parser **atual** e grava, para cada um, um
JSON-esqueleto em `gabaritos/`. O esqueleto **não é o gabarito** — é o
ponto de partida para você corrigir à mão. O script não decide o que está
certo; só grava o que o parser viu hoje.

### Formato de cada arquivo (`gabaritos/<formato>__<nome>.json`)

```json
{
  "fonte": "tests/fixtures/txt/prova_completa_dot.txt",
  "formato": "txt",
  "gerado_por": "parser atual (heurísticas) — pipeline.run_file",
  "rotulado": false,
  "exercicios": [
    {
      "identificador": "1",
      "enunciado": "texto do enunciado",
      "alternativas": [
        {"rotulo": "A", "texto": "texto da alternativa"}
      ]
    }
  ]
}
```

- `identificador`, `enunciado` e `alternativas` são exatamente o que o
  prompt pediu: para cada exercício, o identificador esperado, o texto do
  enunciado e as alternativas.
- `enunciado`/`texto` vêm achatados (mesma função que a interface gráfica
  usa para a prévia — `gui_model.blocks_text`): uma equação vira
  `[equação]`, uma imagem vira `[imagem]`. Nenhum fixture atual tem equação
  ou imagem dentro de um enunciado/alternativa usado nestes documentos, mas
  se algum tiver, é assim que aparece — e permanece assim no gabarito
  corrigido, já que o gabarito descreve texto, não XML/blocos.
- `"rotulado": false` é o único campo que não vem do parser (nos dois
  modos). Só existe para proteger seu trabalho: enquanto estiver `false`,
  rodar o gerador de novo (por exemplo depois de um fixture mudar)
  sobrescreve o arquivo à vontade. Assim que você terminar de revisar um
  documento, **troque para `true`** — a partir daí o gerador pula esse
  arquivo e nunca mais mexe nele, nos dois modos.

### Como rotular

Edite o JSON diretamente:

- Corrija `identificador`, `enunciado` e `texto` onde o parser errou —
  juntou dois exercícios, cortou uma alternativa no meio, incluiu o rótulo
  da alternativa dentro do texto, etc.
- Acrescente um exercício inteiro (novo bloco em `exercicios`) se o parser
  perdeu um inteiro; remova um se o parser inventou um que não existe no
  documento original.
- Quando o documento não tem exercício nenhum de propósito (por exemplo
  `txt__sem_exercicios.json`), deixe `"exercicios": []` e marque
  `"rotulado": true` mesmo assim — isso também é um gabarito válido.
- No fim, `"rotulado": true`.

Os fixtures incluem casos difíceis de propósito (`malformed_ambiguous`,
`numeracao_nao_sequencial`, `enunciado_vazio`...) — são os documentos em
que a diferença entre o parser e um LLM mais interessa, não precisam ser
excluídos da rodada.

### Modo cego

```bash
python experiments/llm_eval/gerar_gabarito.py --modo cego --entrada C:\provas\reais
```

Para cada `.txt`/`.docx` da pasta indicada em `--entrada` (não desce em
subpastas), grava em `gabaritos_reais/` um JSON **sem rodar o parser**:

```json
{
  "fonte": "C:/provas/reais/lista_fisica.docx",
  "formato": "docx",
  "gerado_por": "nenhum — modo cego, só extração (sem parser)",
  "rotulado": false,
  "texto_bruto": "...",
  "exercicios": []
}
```

- `"texto_bruto"` vem só da camada de **extração** (`extraction/docx.py` /
  `extraction/txt_extractor.py`) — a mesma que lê o arquivo para o parser
  normalmente usar, mas sem o segundo passo, o de segmentar. Numa prova em
  DOCX, uma equação vira `[equação]` (ou `[equação em destaque]`) e uma
  imagem vira `[imagem]` — os mesmos marcadores que a interface usa —, só
  para o JSON ficar legível; o parágrafo original continua lá, com
  qualquer "1." ou "a)" que ele tivesse, exatamente como no documento. Uma
  prova em TXT vem como foi lida, sem nenhum tratamento.
- `"exercicios": []` sempre começa vazio. É você quem preenche — abrindo o
  documento original (não dá pra segmentar só olhando `texto_bruto`
  tentando "ajudar": o ponto é rotular do zero, do jeito que um humano
  leria a prova pela primeira vez).
- Rotular aqui segue o mesmo formato do modo fixtures: cada item de
  `exercicios` com `identificador`, `enunciado`, `alternativas` (lista de
  `{"rotulo", "texto"}`), e `"rotulado": true` no final.

## Próximos passos (ainda não implementados)

2. **Métricas**: precisão/recall de fronteira de exercício e de
   alternativa, taxa de documentos 100% corretos; para o LLM, também se ele
   alterou o texto original (viola "nada se perde/reescreve").
3. **Runner do LLM**: prompt fixo, temperatura 0, saída em JSON, tempo por
   documento.
4. **Relatório**: tabela parser × LLM, em Markdown e CSV.

Cada um só começa depois que os gabaritos — em `gabaritos/` e, sobretudo,
em `gabaritos_reais/`, que é quem decide o resultado — estiverem
rotulados.
