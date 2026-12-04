# Medição (Fase 1)

Tudo em `experiments/medicao/` e `tools/`; os PDFs ficam fora do repositório, em `<DADOS>\corpus\`. `<DADOS>` é a pasta de dados, dada pela variável de ambiente `PROVARQ_DADOS` (padrão: a pasta `dados` no diretório de onde o comando roda).

- **Corpus sintético** (gerado em outro lugar): `<DADOS>\corpus\sintetico\train|val|test\<id>.pdf` com `<id>.gt.json` ao lado
  (contrato em `docs/formato_gt.md`). Medir: `python experiments/medicao/medir.py --dir <DADOS>\corpus\sintetico\val`.
- **Saída do `medir.py`** (em `<dir>\_medicao\`, ou `--out`): `resumo.md` (leia primeiro: totais, piores PDFs, acurácia por papel),
  `por_pdf.csv`, `por_template.csv`, `por_feature.csv` e `confusao.csv`. Precisão, revocação e F1 casam por número **e** texto (>= 0,9).
  Os papéis de `blocks` lidos pelo programa são inferidos da estrutura: é aproximado, e `(ausente)` é o que nenhum texto lido reproduz.
- **Corpus público**: `python tools/baixar_corpus.py` baixa a lista de `tools/corpus_publico.csv` (provas e gabaritos do ENEM/INEP,
  conferidos) para `<DADOS>\corpus\publico\`, com SHA-256 em `manifest.json`; `--verificar` só confere as URLs. Não há gabarito por item
  para eles. As provas da OBMEP não estão na lista: as URLs que tentei deram 404, e entram quando alguém achar o endereço oficial.
- **PDFs reais**: `python experiments/medicao/gold_real.py gerar|comparar` (esperado × obtido de exercícios / soluções / seções, com `status`, `origem` do esperado e a `situação`
  confere / diverge; `gold_real_tabela.md`). Blocos errados conhecidos dos reais: `docs/gold_blocos_reais.csv`.
- **Confiança**: `python experiments/medicao/confianca.py` regenera `confianca.md` (a seção "Leitura" é preservada).
  **Ida e volta**: `python experiments/medicao/ida_e_volta.py [--pdf]` relê o Word/PDF gerado e compara as contagens.
- **Métrica de seção**: os títulos auxiliares ("Exercícios", "Questões", "Gabarito", "Respostas", "Resolução" e variantes feitas só dessas palavras, como
  "Gabarito comentado") saem **dos dois lados** antes do F1 de seções, e a quantidade que o programa devolveu aparece à parte (`secoes_auxiliares`
  em `por_pdf.csv` e uma linha no `resumo.md`). O que conta como seção são os títulos de conteúdo ("1. Plano cartesiano", "Matemática – Questões de 11 a 20").
- **Disciplina**: ajustar olhando só `train` e `val`; o `test` roda uma vez por rodada, no fim, para o número reportado. Os 17 PDFs de `gold_real.csv` são o
  guarda de regressão (contagens de exercícios, soluções e seções não podem piorar; zero_perda com 0 defeitos).
- **Árbitro de blocos** (`experiments/arbitro_llm/arbitro.py`; o árbitro foi retirado do produto e o código ficou nos experimentos): `medir.py --arbitro {nenhum,oraculo,aleatorio,fake} [--semente N]` mede com o árbitro escolhido (as colunas de F1 e uma tabela
  de consultas, trocas, trocas que corrigiram, que estragaram e a taxa de dano no `resumo.md`); `comparar_arbitros.py` roda todos sobre os mesmos PDFs em train, val e nos 17 reais
  (`comparacao_arbitros.md`); `cobertura_arbitro.py` diz em que confiança o parser marcou cada bloco errado e quantos erros chegam ao árbitro (`cobertura_arbitro.md`); `zero_perda.py --arbitro aleatorio:N`
  confere o invariante de zero perda com um árbitro que erra à vontade. Oráculo e aleatório só existem em `experiments/medicao/arbitros.py`.
- **Critério de aceite para ligar um modelo real por padrão** (a medição com o modelo real foi feita e o critério não fechou): **taxa de dano = 0** em train e val (nenhuma troca em que o rótulo de antes estava certo) **e** nenhum F1 de
  exercícios, soluções ou seções menor que o da leitura sem árbitro, **e** zero_perda com 0 defeitos (b) nos 17 PDFs com o modelo ligado. O oráculo é o teto (em train e val ele só tem o que ganhar nas seções) e o aleatório,
  o piso. Nos reais só se mede a correção dos blocos de `gold_blocos_reais.csv` e se as contagens de `gold_real.csv` pioram; o dano fora deles não se mede (não há gabarito por bloco).
- **Gold dos reais e rotulagem.** `gold_real.py` ganhou `situação` (confere / diverge), `origem` e `secoes_com_aux_esperado` (conferem 8 de 11). `eixo_estrutura.py` mede o eixo de estrutura da confiança (informativo; `eixo_estrutura.md`). `tools/gerar_folha_rotulagem.py` e `tools/importar_gold_blocos.py` fazem a rotulagem
  humana dos blocos dos PDFs reais (só avaliação; `docs/gold_blocos_reais.md`). `tools/medir_tempo_arbitro.py` mede o tempo por documento com o servidor falso (`tempo_arbitro.md`; a medição com o modelo real está no item seguinte). O assistente local (`--assistente`, ou a caixa da janela), que usava o `llama-server`
  por `pipeline/llm.py`, foi retirado do produto.
- **O árbitro com modelo real.** `tools/validar_cadeia_llm.py` (sanidade da cadeia e latência com o servidor real), `medir_llm.py` (train e val, com as respostas do modelo gravadas e reaplicadas por `CachedArbiter` para cada versão da confiança e cada limiar), `relatorio_llm.py` (o relatório e a escolha do τ **só no val**), `coletar_reais_llm.py` e `analisar_reais_llm.py` (os 17 PDFs e os 199 casos rotulados do gold revisado, com o τ fixo e intervalos de Wilson de 95%); `llm_reais_estatisticas.py` (McNemar exato, Brier, ECE e risco–cobertura; recalculado com duas correções do autor, R191 e R009, sem mudança nos acertos com τ: parser 187, LLM 142 e TF-IDF 183 de 199) e `concordancia_gold.py` (assistente × autor; 26 de 30 na revisão independente),
  `tools/arbitro_tfidf.py` (o árbitro clássico de referência, fora do pacote) e `zero_perda.py --arbitro cache` (confere o zero perda reaplicando as decisões gravadas). Resultado e decisão: `llm_medicao.md`, `llm_reais.md` e `experiments/arbitro_llm/empacotamento.md` (o assistente não foi integrado ao produto).
