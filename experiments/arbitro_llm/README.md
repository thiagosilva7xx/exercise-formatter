# Árbitro de blocos com um modelo de linguagem: avaliado e não integrado

Esta pasta guarda o árbitro que **saiu do produto**: um modelo de linguagem local que escolhia o rótulo de blocos que o leitor de PDF tinha marcado com dúvida (se um número abre um exercício, se um título abre uma seção). Ele foi medido de ponta a ponta e **não ficou**: nos 199 casos reais rotulados acertou 71% contra 94% do parser (corrige 4 e estraga 49), e o critério de aceite nos conjuntos sintéticos (dano zero, nenhum F1 menor, zero perda) não fechou. O resultado negativo é um resultado do trabalho, e por isso o que o reproduz não foi apagado.

O produto não tem mais opção de linha de comando, caixa na janela, gancho no leitor nem empacotamento do árbitro. O **intérprete de pedidos** (`src/exercise_formatter/pipeline/interprete.py`) e o motor de inferência (`pipeline/llm.py`) continuam no código-fonte, como biblioteca, fora do executável.

## O que há aqui

| arquivo | para que serve |
| --- | --- |
| `arbitro.py` | os pedidos e as decisões, os pontos de decisão (`PONTOS`) e seus efeitos (`EFEITOS`), `collect_requests`, `arbitrate`, `NullArbiter` e `FakeArbiter` |
| `prompt_arbitro.py` | o prompt do modelo, os papéis e a tradução papel → rótulo do parser |
| `llm_arbitro.py` | `LLMArbiter` e o servidor com a confiança da escolha (`LlamaServerArbitroBackend`) |
| `assistente.py` | acha o modelo e o servidor e monta o árbitro (`abrir_assistente`) |
| `visao.py` | `DocumentView`, o documento como o árbitro o via (saiu de `parsing/docx_parser.py`) |
| `structure_axis.py` | o eixo de estrutura da confiança (só medição; saiu de `parsing/`) |
| `leitura.py` | ler um PDF **com** o árbitro, sem gancho no parser: `Overrides`, `parse_com_overrides`, `document_from_rich`, `run_pdf` |
| `modelos.py` | `ArbiterChange`, `ArbiterSummary` e `ExerciseDocumentComArbitro` (o `ExerciseDocument.arbiter` de antes) |
| `empacotamento.md` | histórico: como o modelo e o servidor seriam empacotados |
| `testes/` | os testes do árbitro (rode com `python -m pytest experiments/arbitro_llm` a partir da raiz) |

Os scripts de medição estão em `../medicao/` e `../../tools/` e importam este pacote (`from arbitro_llm... import ...`).

## Como reproduzir os números

**Sem modelo, sem servidor** (as respostas do modelo já estão gravadas em `reais_q4.jsonl`, fora do repositório):

```
python experiments/medicao/llm_reais_estatisticas.py   # parser 187/199, LLM 142/199 (4 correções, 49 danos), TF-IDF 183/199 (0 / 4)
python experiments/medicao/concordancia_gold.py
python experiments/medicao/analisar_reais_llm.py
```

**Com o modelo vivo** (precisa do arquivo `.gguf` e do `llama-server`; ver `empacotamento.md`): `experiments/medicao/medir_llm.py`, `coletar_reais_llm.py`, `coletar_casos_faltantes.py` e `tools/medir_tempo_arbitro.py`.

## A leitura com decisões reaplicadas

O produto antes da retirada tinha, no parser, um parâmetro `overrides` e, no `pipeline`, os parâmetros `arbiter` e `arbiter_config`. Sem eles, `leitura.parse_com_overrides` repete o mesmo efeito trocando, só durante a chamada, as funções do `docx_parser` que consultavam as decisões (o título de seção forçado ou recusado, e os marcadores descartados entram na lista de trechos bloqueados dos três pontos em que o produto a passava). Foi conferido contra o código de antes da retirada: reaplicando as decisões gravadas (τ = 0,5) nos PDFs reais, exercícios, seções, avisos e trocas saem **idênticos**.
