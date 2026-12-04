# Empacotamento do modelo de linguagem local (histórico)

> **Aviso:** o árbitro de blocos que este documento descreve foi retirado do produto (ver o `README.md` desta pasta). O pacote atual não leva modelo, servidor nem DLL de modelo de linguagem, e as opções de linha de comando e de janela citadas abaixo não existem mais. O texto fica como registro de como o árbitro seria empacotado e de como foi medido, e vale para quem reproduzir os experimentos.

Esta rodada só entregou a interface (`pipeline/llm.py`: `LLMBackend`, `FakeBackend`, `LlamaCppBackend` como esqueleto, `LLMArbiter` e `LLMInterpreter`). Nenhum modelo, binário nem peso foi
baixado ou instalado, e nenhum dos comandos abaixo foi executado. Os tamanhos são **ordens de grandeza de memória** (conferir na hora de escolher o modelo e a versão), não medições.

O orçamento: o `onedir` do último pacote real (2/11/2026) tem 525,2 MiB (550,7 MB, com o LibreOffice reduzido e o PyMuPDF). A meta total é **2 a 3 GB ou menos**, então o modelo tem de caber em cerca de 1,5 a 2,3 GB:
um modelo de 1,5 B parâmetros em 4 bits (Q4_K_M, GGUF) fica perto de 1 GB; um de 3 B, perto de 2 GB. Um de 3 B em 4 bits com o programa atual encosta nos 2,6 GB: cabe, sem folga para um segundo modelo.

## Opção A: binário pré-compilado do llama.cpp, por subprocesso (a que o esqueleto assume)

O `llama-cli` (ou o `llama-server`) das versões publicadas do llama.cpp, para Windows x64 (a variante de CPU), vai numa pasta `llm/` ao lado do `Provarq.exe`, com o `.gguf`.

Prós
- **Nenhum compilador, nenhum hook do PyInstaller**: o programa só roda um `.exe` externo (`subprocess.run` com tempo limite). Se o binário ou o modelo não estão lá, `criar_backend` devolve `None` e tudo funciona como hoje.
- Um travamento ou estouro de memória do modelo derruba o subprocesso, **não a janela**; o tempo limite mata o processo.
- Atualizar o llama.cpp ou trocar o modelo é trocar arquivos, sem reempacotar o Python. A saída restrita por gramática (`--grammar`) e por esquema (`--json-schema`) é nativa.
- Licenças separadas e claras: llama.cpp é MIT; cada modelo tem a sua (conferir a do modelo escolhido antes de distribuir; o programa é AGPL-3.0-or-later).

Contras
- Cada consulta **carrega o modelo de novo** (segundos em CPU), a menos que se use o `llama-server` local (um processo que fica de pé, com HTTP em `127.0.0.1`): aí há porta, ciclo de vida e encerramento do processo para cuidar (e antivírus e firewall do Windows podem reclamar do servidor).
- Os argumentos de linha de comando mudam entre versões do llama.cpp (o esqueleto usa `-m`, `-p`, `--temp`, `-n`, `-c`, `--grammar`, `--json-schema`, `--no-display-prompt`): é preciso fixar uma versão e conferir.
- O binário do llama.cpp traz as suas DLLs (ggml, e as de CPU por conjunto de instruções, AVX2 e outras): dezenas de MB no pacote e um conjunto de DLLs a escolher conforme as CPUs dos computadores das escolas.
- A confiança do modelo na resposta (``Decisao.confianca_do_modelo``) não sai do `llama-cli` simples; precisa de probabilidades por token (o servidor as expõe em algumas versões; a conferir na versão escolhida). Sem ela, o `LLMArbiter` devolve confiança 0 e nenhuma troca passa do limiar (o padrão seguro).

## Opção B: `llama-cpp-python` dentro do programa

O pacote `llama-cpp-python` (ligação do llama.cpp), chamado direto do Python, com o PyInstaller empacotando a biblioteca.

Prós
- O modelo pode ficar **carregado na memória** entre consultas (o custo de carga se paga uma vez por sessão), e a gramática e as probabilidades por token (`logprobs`) vêm pela API, sem ler texto de saída.
- Um só artefato para instalar e testar; o código de chamada é Python puro.

Contras
- No Windows, só há rodas pré-compiladas de CPU em índices extras de terceiros; sem elas é preciso um compilador C++ (Visual Studio Build Tools) e CMake **na máquina de build**, e o build do PyInstaller precisa de um hook para coletar as DLLs (`collect_dynamic_libs("llama_cpp")`) e os arquivos de dados. Uma versão nova do Python ou do pacote pode quebrar esse build.
- O modelo roda **dentro do processo da janela**: um erro de memória ou um travamento nativo derruba o programa (e o tempo limite de uma consulta é mais difícil de impor sem uma thread ou processo à parte).
- Pesa no pacote (as bibliotecas nativas mais as dependências do pacote Python) e no `onedir` já grande; a verificação de licenças de terceiros (`pipeline/third_party.py`) passa a cobrir mais um componente.

## Recomendação

Começar pela **A com o binário do `llama-cli` por subprocesso** (é o que o esqueleto já assume): isola falhas, não mexe no build do PyInstaller e mantém "sem modelo, tudo igual". Se o tempo de carga do modelo por consulta
for inaceitável na medição da etapa 7 (CPU de escola), passar para o `llama-server` local (ainda opção A) antes de considerar a B. O árbitro é consultado só em blocos de confiança média e baixa e com teto de 120 consultas por documento
(`ArbiterConfig.max_consultas`), de modo que o custo por documento é limitado e mensurável. Medir na etapa 7: tempo por consulta e por documento em CPU, memória de pico e o tamanho do pacote com o modelo.

## O que nunca muda

O modelo **só escolhe** dentre um conjunto fechado, com a saída presa por gramática ou esquema, temperatura 0 e tempo limite; não gera, resume nem reescreve texto de exercício. Toda troca de rótulo vira um aviso
`arbitro_alterou` visível na saída, e todo pedido interpretado exige a confirmação explícita do usuário e vai para o log.

## `LlamaServerBackend` (etapa 7A): como funciona e como a confiança é calculada

`pipeline/llm.py` inicia o `llama-server` como **processo filho**, só em `127.0.0.1` (porta livre escolhida na hora; nenhuma rede externa), espera o `/health` ficar 200 (até `timeout_inicio`, 60 s por padrão) e pergunta por `POST /completion` com `temperature: 0`, `seed: 0`,
`grammar` (GBNF que só deixa passar os rótulos permitidos e `manter`) e `n_probs`. Encerra **somente o filho que iniciou** (guarda o `Popen` e o PID; nunca procura nem mata outro processo) e se registra no `atexit`. Nada disso foi executado contra um `llama-server` real: o servidor
falso dos testes (`tests/fixtures/fake_llama_server.py`) imita a API, e os nomes dos campos devem ser conferidos na versão escolhida (a etapa 7B).

**Confiança do modelo** (`confianca_da_decisao`): o produto das probabilidades dos tokens que **decidem** o rótulo, isto é, os que cobrem o menor começo do rótulo que nenhuma outra opção tem (`prefixo_decisivo`). Os tokens depois disso são forçados pela gramática e não entram
(não se penaliza o modelo por completar "exercicio" depois do "exe"). As probabilidades vêm de `completion_probabilities` nos dois formatos do servidor: o antigo (`content` e `probs[].tok_str/prob`) e o novo (`token` e `logprob`, ou `prob` pós-amostragem). Se o servidor não as devolve, ou não
casam com o rótulo, a confiança fica ausente (0 no árbitro) e a troca não passa do limiar: o padrão seguro. **Ressalva a medir na 7B:** conforme a versão, as probabilidades são as da distribuição antes ou depois da gramática; antes dela, o decisivo pode parecer menos confiante do que é.

**Falhas** (servidor não inicia, tempo esgotado, JSON inválido, processo morto, rótulo fora do permitido): `BackendIndisponivel`, que o `LLMArbiter` transforma em `manter` com o motivo em `Decisao.aviso`; a leitura registra **um** aviso `arbitro_indisponivel` por documento (quantas consultas falharam e o primeiro motivo) e conta em `ArbiterSummary.failures`.
Depois de 3 falhas seguidas o assistente é dado como fora do ar e o resto do documento nem é perguntado. Nenhuma exceção interrompe a leitura nem a exportação.

## Etapa 7B.0: onde está o `llama-server` (como o usuário configura)

O pacote **não leva servidor nem modelo**. O assistente precisa de dois arquivos do usuário: o modelo `.gguf` (`--assistente CAMINHO.gguf`, `PROVARQ_ASSISTENTE` ou a janela) e o `llama-server`.

**Opção A, nesta máquina de desenvolvimento (WSL):** o Windows não tem `llama-server.exe`; o do WSL (`/home/USUARIO/provarq-llm/llama.cpp/build/bin/llama-server`, build 12207, commit 998200491, só CPU) é alcançado pelo Windows em `127.0.0.1:porta` (o encaminhamento local do WSL2). A variável
`PROVARQ_LLAMA_SERVER` guarda o **comando como modelo**, uma palavra por argumento (aspas agrupam; use `/` nos caminhos), com `{modelo}`, `{modelo_wsl}` (o mesmo caminho como o WSL o vê), `{porta}`, `{threads}` e `{contexto}`:

    wsl.exe -d Ubuntu-22.04 -- /home/USUARIO/provarq-llm/llama.cpp/build/bin/llama-server -m {modelo_wsl} --host 127.0.0.1 --port {porta} -c {contexto} -t {threads} --parallel 1 --no-webui

O comando **precisa conter `--host 127.0.0.1`**; sem isso (ou com outro endereço) o backend o recusa e não inicia nada. Encerrar o filho (`wsl.exe`) encerra o `llama-server` do Linux (conferido: nenhum processo sobra; o desaparecimento leva alguns segundos).

**Opção B, para o usuário final (Windows puro):** baixar o zip **CPU** oficial do llama.cpp para Windows (a página de versões do projeto, arquivo `llama-<versão>-bin-win-cpu-x64.zip`), descompactar numa pasta, e apontar `PROVARQ_LLAMA_SERVER` (ou `EXERCISE_FORMATTER_LLAMA_SERVER`) para o `llama-server.exe` dentro dela; ou deixar o `llama-server.exe` na mesma pasta do `.gguf` (ou em `llm` ao lado dele, ou no `PATH`), e então
`--assistente C:/caminho/modelo.gguf` basta. Use um build recente (a API de `/completion` com `n_probs` devolve `logprob` e `top_logprobs`; ver a seção seguinte). O nome exato do arquivo do zip varia por versão: conferir na página. Nada disso é baixado ou instalado pelo programa.

## Etapa 7B.2: a API real do llama-server (build 12207, commit 998200491)

**Campos conferidos** com o servidor real (o servidor falso já imitava este formato, `ok_novo`; nada precisou mudar no parsing): `POST /completion` com `prompt`, `grammar`, `temperature: 0`, `n_predict: 12`, `cache_prompt: false`, `seed: 1` e `n_probs: 5` devolve `content` (o papel) e `completion_probabilities`, uma entrada por token gerado:
`{"id", "token", "bytes", "logprob", "top_logprobs": [{"token", "logprob", ...}]}`, inclusive o token final de fim de resposta (`<|im_end|>`, texto vazio). Com `post_sampling_probs: true` o servidor devolve `prob: 1.0` em tudo (renormalizado pela gramática), inútil como confiança: **não se usa**.

**Como a confiança é calculada na prática.** `exp(logprob)` de cada token, no formato padrão, que é a distribuição do modelo **antes da gramática** sobre todo o vocabulário (os `top_logprobs` trazem tokens que a gramática proíbe, como "Cover" ou "An"; a ressalva da etapa 7A fica resolvida). A confiança é o **produto das probabilidades dos tokens que decidem** o papel: os que cobrem o menor começo do papel que
nenhum outro candidato tem (`prefixo_decisivo`); o token final não entra. Exemplos reais: `cover` entre `cover`/`subject_heading`: 0,9997; `section_body` (token `section`, depois `_body`): 0,99998. Quando a decisão depende de tokens além do primeiro (`answer_key_heading` x `answer_key_subheading`), o produto os inclui, e cai.

**Sanidade da cadeia** (`tools/validar_cadeia_llm.py`, `experiments/medicao/llm_sanidade.md`): os 20 prompts de referência, o GGUF Q4_K_M e a gramática de cada um: **18 de 20** (abaixo do corte de 19). Diagnóstico (nada mais foi medido antes disso): não é defeito da cadeia. Os prompts têm em média 236 tokens (o LEIA-ME diz ~229: o template de chat e os tokens especiais são lidos certo); as 80 repetições deram as mesmas respostas;
a gramática sempre devolve um candidato. Os dois erros são do modelo: `section_title`→`header` (id 376, o "par crítico" do LEIA-ME: 0,64 para `header` no Q4_K_M e 0,82 no Q8_0, **erra nos dois**) e `answer_key_subheading`→`answer_key_heading` (id 778, 0,995 no primeiro token `answer` e decidido nos seguintes; **só erra no Q4_K_M**, quantização). O **Q8_0 acerta 19 de 20**. A confiança média dos erros é 0,62, a dos acertos 0,99.

**Latência real por decisão** (CPU, WSL, Q4_K_M, prompt ~236 tokens, 100 decisões por configuração): 12 threads: média 1,36 s, mediana 1,30 s, p95 2,10 s; 6 threads: média 1,49 s, mediana 1,50 s, p95 1,95 s. **Subida do servidor:** 10,5 s (12 threads) e 11,9 s (6); a 1ª decisão leva 1,3 a 1,4 s. Bate com o LEIA-ME (1,15 s e 1,41 s).

**Sem console.** A janela do .exe roda sem console. O backend inicia o servidor com `stdin`, `stdout` e `stderr` em `DEVNULL` e `CREATE_NO_WINDOW`. Testado de verdade (`tests/integration/test_sem_console.py`): um script lançado por `pythonw.exe` sem console e com os handles padrão nulos (`sys.stdout`, `sys.stderr` e `sys.stdin` são `None`) sobe o servidor, pergunta, e o encerra sem erro e sem janela. Observação: nesse cenário um `Popen` comum também funciona;
o `WinError 6` da 7A vinha de handles inválidos (não nulos) herdados do pytest, e o backend, por não herdar nenhum canal, vale nos dois casos.

## Etapa 7B: o resultado da medição e como o usuário instala o servidor e o modelo

**Decisão (segundo o critério fechado): o assistente LLM fica DESLIGADO por padrão.** O critério era dano 0 em train e val, nenhum F1 menor e zero_perda com 0 defeitos. Com o τ escolhido só no val (**0,5**, versão `pre`): no val, 7 correções e 0 danos (seções de F1 0,9067 para 1,0000); no train (inflado para o LLM, que treinou nos templates T01 a T28), 18 correções e **1 dano** (F1 de exercícios 0,9995); nos 17 PDFs reais, o LLM destrói estrutura que o parser lê certo
(Matemática Básica 49/49/9 vira 9/43/2; a lista de questões 27/27/0 vira 27/7/20; Geometria Analítica 49/49/8 vira 48/40/4; as 10 soluções da Isomeria somem) e, nos 199 casos rotulados (gold revisado pelo autor em 14/11/2026), **corrige 4 e estraga 49** (acerto 71% contra 94% do parser; McNemar exato p = 7×10⁻¹¹). Das 24 trocas que ele propõe com confiança de 0,9 ou mais, o humano confirma 3. Antes da revisão eram 3 e 47 em 194 casos (73% contra 95%). As duas correções do autor depois da revisão (R191 e R009 passam a `secao`) não mudam nenhum desses números: uma acerta e a outra erra para os três árbitros (`experiments/medicao/llm_reais_estatisticas.md`). O TF-IDF de referência não estraga nada em train e val e estraga 4 nos reais.
Números em `experiments/medicao/llm_medicao.md` e `llm_reais.md`. O código fica no programa, **experimental**, atrás de `--assistente` e da caixa da janela, como relatório de experimento: ligar um modelo treinado com texto sintético e sem layout exige um modelo de formato v2 (com atributos de layout) treinado com dados que se pareçam com os reais.

**Instalação pelo usuário (nada vem no pacote):**
1. O **servidor**: o zip CPU oficial do llama.cpp para Windows (opção B acima), ou um comando próprio em `PROVARQ_LLAMA_SERVER`. O usuário o descompacta onde quiser.
2. O **modelo**: um arquivo `.gguf` do usuário (neste projeto, `qwen15-Q4_K_M.gguf`, 0,92 GiB, um modelo de 1,5 bilhão de parâmetros, Apache 2.0, com um adaptador QLoRA treinado em texto sintético e quantizado para Q4_K_M; sha256 no `LEIA-ME.txt` do pacote de integração). Nenhum modelo é distribuído com o programa.
3. Apontar: `--assistente C:/caminho/modelo.gguf` (CLI) ou `PROVARQ_ASSISTENTE`; na janela, a caixa "Assistente local (experimental)" só habilita com modelo e servidor configurados, e fica desligada por padrão. O servidor sobe **só na primeira consulta** (conferido em teste e na medição: ~10 a 19 s, uma vez por execução) e é encerrado ao fim. Um documento sem bloco ambíguo nunca o inicia.
