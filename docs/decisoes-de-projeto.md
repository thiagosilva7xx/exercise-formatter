# Decisões de projeto (o que sobrou dos comentários e docstrings de `src/`)

Registro histórico: parte do que está descrito aqui, como o assistente local, foi retirada do produto.

Gerado **antes** de remover os comentários e as docstrings de `src/exercise_formatter/**/*.py` (um comentário curto por classe é o que fica no código). Cada texto abaixo é o original, na ordem do arquivo, agrupado por módulo e por função ou classe (`(módulo)` é o texto do arquivo todo). Docstrings entram com o recuo removido (`inspect.cleandoc`), sem mais nada mudado; um comentário de várias linhas seguidas vira um bloco só.

**Não é uma seleção feita à mão:** entra **tudo** com 40 caracteres ou mais, sem separar o que registra uma decisão, uma alternativa descartada, uma medição ou o comportamento de um PDF do que só descreve a função: separar à mão 1,1 MB de código arriscava perder justo o que importa. Ficam de fora só os separadores (`# ----`), as diretivas de ferramenta (`# noqa`...) e os textos com menos de 40 caracteres. O que o código fazia continua no código; aqui está o porquê.

## `__main__.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Ponto de entrada de ``python -m exercise_formatter``.
~~~~

## `cli.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Interface de linha de comando: arquivo TXT ou DOCX -> JSON de inspeção
e/ou DOCX ou PDF reorganizado.

Camada de entrada, acima do pipeline. Não conhece regex nem regras de
parsing: só interpreta argumentos, chama ``pipeline.run_file`` (que escolhe
o pipeline pela extensão do arquivo), serializa com
``json_export.to_json`` (o mesmo exportador usado como biblioteca), gera o
Word com ``output.docx_writer.write_docx`` e o PDF com
``output.pdf_writer.write_pdf`` (os mesmos geradores usados como biblioteca)
e traduz falhas em mensagens legíveis e códigos de saída.

As saídas são independentes e podem sair na mesma execução: `--output` grava
o JSON, `--output-docx` grava o Word e `--output-pdf` grava o PDF. Sem
nenhuma delas, o JSON vai para a saída padrão.

Códigos de saída:

- ``0`` — sucesso (inclusive quando nenhum exercício é identificado,
  caso em que um aviso é emitido em stderr);
- ``1`` — falha ao ler a entrada ou gravar a saída: arquivo ausente,
  ilegível ou fora de UTF-8 (TXT), DOCX inválido, extensão não suportada
  ou ``python-docx`` não instalado ao processar um DOCX; ``--output-pdf``
  sem o LibreOffice (o conversor) ou com a conversão falhando;
- ``2`` — argumentos inválidos (código padrão do ``argparse``);
- ``3`` — ``--model`` e o lugar das questões no modelo não está decidido: o modelo precisa
  que o professor o marque (``needs_user_mark``: ``--list-model-blocks`` e ``--insert-at``,
  ou o marcador ``{{QUESTOES}}``) ou só o marcador resolve (``needs_explicit_marker``). A
  mensagem diz como agir, e **nada é gravado**.

O JSON vai para stdout; mensagens de erro, avisos e o resumo de
``--output`` vão para stderr, para que a saída padrão possa ser
redirecionada ou encadeada sem ruído.
~~~~

*comentário no fim da linha, linha 69*

~~~~text
o modelo precisa que o professor marque onde entram as questões
~~~~

*comentário, linha 71*

~~~~text
Uma coluna, como uma prova comum. Fica aqui e não no ``argparse`` para que
se possa distinguir "não pediu" de "pediu 1".
~~~~

### `CliError`

*docstring, linha 77*

~~~~text
Falha esperada de uso (arquivo ausente, ilegível, etc.), já com
mensagem pronta para o usuário.
~~~~

### `_build_parser`

*comentário, linha 123*

~~~~text
O padrão fica em DEFAULT_COLUMNS, e não aqui: assim dá para saber
se a opção foi escrita, e avisar quando ela não teria efeito.
~~~~

### `_abrir_assistente`

*docstring, linha 258*

~~~~text
O assistente local, se foi pedido (a opção ou a variável de ambiente) e dá para ligá-lo; senão ``None`` e a leitura é a de sempre.
~~~~

### `_check_output`

*comentário, linha 286*

~~~~text
Sem esta verificação, --output apontando para a própria entrada
(ou para o modelo) destruiria o documento de origem.
~~~~

### `_configure_streams`

*comentário, linha 301*

~~~~text
O JSON é exportado com ensure_ascii=False, então o encoding dos
streams importa. Em pipes/redirecionamentos no Windows o padrão é a
code page local, que corromperia (ou recusaria) os acentos — tanto
no JSON quanto nas mensagens em português.
~~~~

*comentário, linha 306*

~~~~text
No stdout também se fixa a quebra de linha em "\n": sem isso o
Windows a converte para "\r\n" e a saída padrão deixaria de ser
idêntica, byte a byte, ao arquivo gravado por --output.
~~~~

### `_execute`

*comentário, linha 326*

~~~~text
Os caminhos de saída são conferidos antes de processar: um caminho
impossível deve falhar imediatamente, e não depois do trabalho todo.
~~~~

*comentário, linha 340*

~~~~text
O mesmo vale para o conversor do PDF: sem ele, não adianta processar.
~~~~

*comentário, linha 352*

~~~~text
O texto de cada falha é o mesmo que a interface gráfica mostra.
~~~~

*comentário, linha 361*

~~~~text
Serializa antes de gravar: se algo falhar, nenhum arquivo parcial
é deixado em disco.
~~~~

*comentário, linha 374*

~~~~text
A saída padrão continua sendo o JSON, mas só quando nenhum arquivo de
saída foi pedido: quem pede um .docx ou um PDF não quer o JSON inteiro
(numa prova com imagens, centenas de KB de base64) despejado no terminal.
~~~~

### `_without_solutions`

*docstring, linha 415*

~~~~text
O documento sem os exercícios de solução, a menos que ``--solutions``: o
equivalente, na CLI, de a interface deixar a solução desmarcada. Avisa
quantos ficaram de fora.
~~~~

### `_report_model`

*docstring, linha 451*

~~~~text
Os avisos e o estilo usado, depois de gravar com modelo.
~~~~

### `NeedsMark`

*docstring, linha 482*

~~~~text
O modelo precisa que o professor marque o lugar das questões (``plan`` traz o resto).
~~~~

### `_model_source`

*docstring, linha 490*

~~~~text
O modelo da execução, depois de conferir **antes de gravar qualquer coisa** que o lugar
das questões está decidido: senão, a mensagem de como agir e a saída com o código próprio.
~~~~

### `_model_report`

*docstring, linha 536*

~~~~text
``--list-model-blocks`` e ``--inspect-model``: só leitura.
~~~~

### `main`

*docstring, linha 602*

~~~~text
Executa a CLI e devolve o código de saída.

Argumentos inválidos encerram via ``SystemExit(2)`` (comportamento do
``argparse``); falhas de arquivo devolvem ``EXIT_ERROR``.
~~~~

*comentário, linha 624*

~~~~text
Opção sem efeito é erro de uso, não algo a ignorar em silêncio: quem
escreveu --columns esperava um .docx ou um PDF em colunas.
~~~~

## `gui.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Interface gráfica (Tkinter/ttk): arquivo TXT, DOCX ou PDF -> exercícios na tela -> Word, PDF e JSON,
com modelos de prova.

A janela é **fina**: desenha e repassa os eventos para o ``gui_controller`` (que decide tudo, sem Tk,
e é testado sem janela). Como a CLI, é uma camada de entrada sobre o ``pipeline`` e o ``output``;
não conhece regex, extração nem parsing.

Quatro áreas, em abas numeradas, mais a barra de status (com o indicador de progresso) e o painel
recolhível de avisos:

1. **Arquivos** — escolher TXT, DOCX ou PDF (botão; sem arrastar e soltar, que exigiria uma
   dependência), a sessão com vários arquivos e os recentes;
2. **Exercícios** — a tabela (caixa de seleção, número, tipo, primeira linha, aviso, confiança), "marcar
   tudo", "desmarcar tudo" e "só enunciados", a ordem de saída e a formatação mantida;
3. **Modelo e campos** — o modelo de prova (biblioteca do usuário ou um arquivo), o cartão do estado
   (os quatro estados), a marcação do lugar das questões e os campos ({docente} e companhia);
4. **Exportar** — Word, PDF e JSON, colunas, fórmulas e figuras, o texto introdutório (com modelo), a
   pasta de saída, "Gerar" e depois "Abrir arquivo" e "Abrir pasta".

As operações demoradas (ler o arquivo, inspecionar o modelo, gerar) rodam num fio de fundo, com o
botão desabilitado e o indicador de progresso; os erros viram diálogo amigável, nunca traceback. Nenhum
erro derruba a janela: uma exceção inesperada num evento vira diálogo e vai para um arquivo de log, já
que o executável empacotado não tem console.

Executar: ``python -m exercise_formatter.gui``. Em alta resolução no Windows a janela liga o DPI awareness
antes de ser criada. Atalhos: Ctrl+O (escolher arquivo), Ctrl+G (gerar), Ctrl+1 a Ctrl+4 (as áreas),
Enter e Esc nos diálogos.

``--self-test ARQUIVO`` (uso interno, para verificar o executável empacotado): processa o arquivo sem abrir
a janela, exercita a exportação em Word (ida e volta, em 1 e em 2 colunas), confere que o Tk inicializa
e imprime um resumo de uma linha; o código de saída é 0 se tudo funcionou e 1 se não.
``--self-test-dir PASTA`` guarda os ``.docx`` gerados. ``--self-test-pdf`` acrescenta a exportação em PDF
(1 e 2 colunas). O ``ARQUIVO`` pode ser um ``.pdf``.

``--gui-selftest`` monta a janela sem mostrá-la e percorre o fluxo inteiro (carregar um TXT, selecionar
exercícios, escolher modelos de teste, marcar o lugar, preencher campos, gerar o Word), sem diálogo modal
(um respondedor de diálogos no lugar dos reais); o código de saída é 0 ou 1.

``--licenses`` imprime os avisos de terceiros e o texto da AGPL v3 e sai, sem abrir janela.
~~~~

*comentário, linha 116*

~~~~text
A ajuda ao passar o mouse (tooltip) de cada controle. A formatação por parte é a da janela anterior:
manter ou tirar negrito, itálico, tachado, sobrescrito e subscrito, por exercício e por parte.
~~~~

*comentário, linha 153*

~~~~text
--- tarefas em segundo plano -----------------------------------------------------------------
~~~~

*comentário, linha 1555*

~~~~text
--- self-test (verificação do executável empacotado) --------------------
~~~~

### `_set_text`

*docstring, linha 145*

~~~~text
Substitui o conteúdo de um painel de texto somente leitura.
~~~~

### `BackgroundRunner`

*docstring, linha 157*

~~~~text
Roda uma função num fio de fundo e entrega o resultado no fio da janela (``done(resultado, erro)``),
para a janela nunca congelar. Só o fio da janela mexe em widget: o fio de fundo só calcula.

``close()`` (ao fechar a janela) cancela o ``after`` pendente e descarta o que ainda chegar: o resultado de
uma tarefa que termina depois de a janela fechar não chama ninguém, e não levanta ``TclError``. Os fios são
``daemon``: nenhum mantém o processo vivo.
~~~~

### `BackgroundRunner.run.target`

*comentário no fim da linha, linha 179*

~~~~text
a janela decide o que mostrar; o fio nunca morre calado
~~~~

### `DeferredRunner`

*docstring, linha 215*

~~~~text
O mesmo contrato, mas a tarefa só roda em ``flush()``: para os testes e o autoteste agirem com a janela
**ocupada** (uma tarefa em andamento), sem fio nenhum.
~~~~

### `ImmediateRunner`

*docstring, linha 242*

~~~~text
O mesmo contrato, no mesmo fio: para os testes e para o autoteste sem janela.
~~~~

### `_idle_only`

*docstring, linha 254*

~~~~text
O manipulador de evento que mexe no estado compartilhado só roda com a janela **livre**: com uma tarefa em
andamento (a leitura de um arquivo, a geração), o evento é ignorado — nunca duas tarefas ao mesmo tempo, e
nenhum clique muda o que a tarefa está lendo ou gravando. ``result`` é o que devolver quando ignora (um
manipulador de tecla devolve ``"break"``); ``revert`` é o método que redesenha o controle, para ele não ficar
mostrando o que não valeu.
~~~~

### `_open_with_system`

*docstring, linha 275*

~~~~text
Abre um arquivo ou uma pasta com o programa padrão do sistema.
~~~~

### `App`

*docstring, linha 282*

~~~~text
A janela principal: quatro áreas em abas, a barra de status e o painel de avisos. Os widgets só
mostram e repassam; o ``Controller`` decide. Os diálogos, as tarefas em segundo plano e a abertura
de arquivos são injetáveis (``dialogs``, ``runner``, ``opener``): é assim que os testes e o
``--gui-selftest`` percorrem o fluxo sem janela modal.
~~~~

*comentário, linha 335*

~~~~text
--- construção -------------------------------------------------------------------------
~~~~

*comentário, linha 456*

~~~~text
--- área 1: arquivos ----------------------------------------------------------------------------
~~~~

*comentário, linha 606*

~~~~text
--- área 2: exercícios ------------------------------------------------------------------------------
~~~~

*comentário, linha 836*

~~~~text
--- as partes de um exercício e a formatação de cada uma -----------------------------------------------
~~~~

*comentário, linha 948*

~~~~text
--- desenho do texto com imagens ---------------------------------------------------------------------
~~~~

*comentário, linha 990*

~~~~text
--- área 3: modelo e campos -----------------------------------------------------------------------------
~~~~

*comentário, linha 1278*

~~~~text
--- área 4: exportar ---------------------------------------------------------------------------------------
~~~~

*comentário, linha 1464*

~~~~text
--- tema, avisos, estado ocupado -------------------------------------------------------------------------
~~~~

*comentário, linha 1522*

~~~~text
--- erros ----------------------------------------------------------------------------------------------------
~~~~

### `App.__init__`

*comentário, linha 305*

~~~~text
O Tkinter não guarda referência para um ``PhotoImage``: sem esta, a figura some do painel.
~~~~

### `App._build_widgets`

*comentário, linha 343*

~~~~text
O ``Notebook`` é só a barra das abas (páginas vazias); o conteúdo de cada aba é montado **uma vez**, aqui, numa
célula só, e a troca mostra uma página e esconde as outras (``grid``/``grid_remove``), sem criar nem
repovoar nada. A página escondida não é desenhada nem recebe o foco do teclado. Trocar a página do
``Notebook`` com o sv-ttk custava 175 a 520 ms (remapeia e redesenha tudo); assim, 60 a 120 ms.
~~~~

*comentário, linha 366*

~~~~text
A barra de avisos recolhível e a de status.
~~~~

### `App.on_close`

*docstring, linha 391*

~~~~text
Fecha a janela, mesmo com uma tarefa em andamento: o executor deixa de entregar resultados (nenhum
callback chega a um widget que já não existe) e os fios de fundo, que são ``daemon``, não seguram o
processo.
~~~~

*comentário no fim da linha, linha 398*

~~~~text
encerra o servidor do assistente, se esta janela o iniciou
~~~~

*comentário no fim da linha, linha 400*

~~~~text
a barra indeterminada tem um ``after`` próprio: sem isto, ele dispara depois do destroy
~~~~

### `App.select_tab`

*docstring, linha 409*

~~~~text
Vai para a aba (a página ou o número). A troca já vale na hora; o evento do ``Notebook`` (que um clique
na aba também gera) chega depois e não muda mais nada.
~~~~

### `App._attach_tooltips`

*docstring, linha 439*

~~~~text
A ajuda de cada controle ao passar o mouse; a ajuda fixa da aba Exportar continua lá.
~~~~

### `App.open_path`

*docstring, linha 523*

~~~~text
Lê o arquivo em segundo plano e o acrescenta à sessão (ou o substitui, se já estava).
~~~~

### `App._on_files_click_row`

*docstring, linha 568*

~~~~text
Liga ou desliga o texto introdutório do arquivo (a coluna da tabela de arquivos).
~~~~

### `App._build_exercises_tab`

*comentário, linha 650*

~~~~text
A formatação mantida do exercício selecionado.
~~~~

### `App._build_parts_panel`

*docstring, linha 697*

~~~~text
A lista das partes do exercício atual (o enunciado e cada alternativa) e, abaixo, os controles de
formatação da parte selecionada, com as ações em lote.
~~~~

### `App._current_ref`

*docstring, linha 839*

~~~~text
O exercício cujas partes o painel mostra: o da seleção única, ou o primeiro de uma seleção
múltipla (as ações em lote partem dele).
~~~~

### `App._refresh_parts`

*docstring, linha 850*

~~~~text
Redesenha a lista das partes do exercício atual e os controles da parte selecionada.
~~~~

### `App._refresh_skill`

*comentário no fim da linha, linha 873*

~~~~text
o texto que se põe agora não é uma digitação
~~~~

### `App._part_states`

*docstring, linha 902*

~~~~text
O estado dos controles da parte selecionada, só dos habilitados (a parte tem a formatação).
~~~~

### `App.apply_to_alternatives`

*docstring, linha 908*

~~~~text
Ação em lote: o estado dos controles da parte selecionada vai para todas as alternativas do exercício.
~~~~

### `App.apply_to_selected`

*docstring, linha 920*

~~~~text
Ação em lote: o estado dos controles vai para a mesma parte (o enunciado, ou todas as alternativas)
de todos os exercícios selecionados na tabela.
~~~~

### `App._show_text`

*docstring, linha 951*

~~~~text
Texto puro num painel; solta as imagens que estavam nele.
~~~~

### `App._show_segments`

*docstring, linha 957*

~~~~text
Escreve os segmentos num painel, desenhando cada imagem no lugar dela. Uma imagem que não
puder ser desenhada vira o seu texto.
~~~~

*comentário no fim da linha, linha 974*

~~~~text
substitui: as imagens do conteúdo anterior podem ser recolhidas
~~~~

### `App._photo_for`

*docstring, linha 977*

~~~~text
O ``PhotoImage`` de um segmento de imagem do arquivo ``number``, ou ``None`` se não der. Nunca
levanta: sem Pillow, com formato desconhecido ou com dado corrompido, a tela cai no ``[imagem]``.
~~~~

### `App.use_model`

*docstring, linha 1077*

~~~~text
Escolhe o modelo e o inspeciona em segundo plano; o cartão mostra o estado.
~~~~

### `App.reinspect.done`

*comentário no fim da linha, linha 1099*

~~~~text
o modelo (ou a marcação) mudou enquanto lia: o resultado é de outro, e é ignorado
~~~~

### `App._after_inspection`

*docstring, linha 1111*

~~~~text
Os estados que pedem uma ação do professor abrem o diálogo na hora.
~~~~

### `App.mark_dialog`

*docstring, linha 1128*

~~~~text
"Marcar onde inserir": a lista dos blocos do modelo e o modo; confirmar guarda a marcação.
~~~~

### `App.on_assistant_toggled`

*docstring, linha 1365*

~~~~text
A caixa "Assistente local (experimental)": só liga com modelo configurado; vale para os arquivos abertos depois.
~~~~

### `App.generate`

*docstring, linha 1424*

~~~~text
"Gerar": o mesmo núcleo da CLI, em segundo plano.
~~~~

### `App.warnings_list`

*docstring, linha 1482*

~~~~text
Os avisos do painel: os do controlador e, discreto, o tema que ficou se o Sun Valley não carregou.
~~~~

### `App._report_error`

*docstring, linha 1525*

~~~~text
Um erro vira diálogo amigável: ``UserError`` já traz título e texto; qualquer outro vai para o
log e aparece sem traceback.
~~~~

### `App._on_callback_exception`

*docstring, linha 1536*

~~~~text
Uma exceção inesperada num evento não fecha nem congela a janela: vira diálogo, e o traceback vai
para um arquivo de log.
~~~~

### `_attach_parent_console`

*docstring, linha 1559*

~~~~text
Anexa ao console de quem abriu o programa, se houver.

No executável empacotado sem console (PyInstaller ``--windowed``) não
existe saída padrão: ``sys.stdout`` e ``sys.stderr`` são ``None``, e
qualquer ``print`` — o resumo do ``--self-test``, uma mensagem do
``argparse`` — se perderia.

``AttachConsole(-1)`` (``ATTACH_PARENT_PROCESS``) pega o console do
processo que lançou este: rodando de um terminal, a saída aparece lá.
Num duplo-clique não há console pai, a chamada falha, e a janela abre
normalmente — por isso o ``try``/``except`` silencioso.

É chamada no início de ``main()``, antes de qualquer escrita.
~~~~

*comentário, linha 1580*

~~~~text
A code page do console é desconhecida: ASCII com escapes evita
texto embaralhado (o resumo do self-test já é ASCII puro).
~~~~

### `_counts`

*docstring, linha 1593*

~~~~text
Exercícios, equações e imagens de um documento processado.
~~~~

### `_export_round_trip`

*docstring, linha 1599*

~~~~text
Gera um ``.docx`` e o reextrai, devolvendo as contagens do que voltou.

É aqui que o **caminho de escrita** é exercitado dentro do pacote, e não
só o de leitura: reinjetar a equação (OMML) e a imagem usa código do
``python-docx`` que ler um documento nunca toca. Um executável a que
faltasse essa parte passaria no resto do self-test e só quebraria na mão
do usuário, na hora de exportar.
~~~~

### `_default_export`

*docstring, linha 1614*

~~~~text
O documento como a interface o exporta de início: sem os exercícios de solução, que
ela deixa desmarcados.
~~~~

### `_round_trip_matches`

*docstring, linha 1623*

~~~~text
A ida e volta bate com o que foi exportado? De um DOCX ou TXT, exatamente. De um PDF, o
Word relido não tem a geometria da página: uma linha de número que o PDF sabia ser de uma
fração volta a abrir exercício, e a fórmula inline que saiu como imagem da linha é uma
imagem a mais. Então volta **ao menos** o que se exportou (nenhum exercício nem imagem
some), e as equações são as mesmas.
~~~~

### `run_self_test`

*docstring, linha 1642*

~~~~text
Processa ``path`` sem abrir a janela, exercita a exportação em Word,
confere que o Tk inicializa e imprime um resumo. Devolve 0 em caso de
sucesso e 1 em caso de falha.

``output_dir`` guarda os ``.docx`` gerados na pasta indicada, em vez de
descartá-los: serve para inspecionar (abrir no Word, medir) o arquivo
que **aquele executável** produziu, e não o que o ambiente de
desenvolvimento produziria. Sem ele, nada fica no disco.

Rodar contra um ``.docx`` é o que prova que a dependência opcional
(``python-docx``) está disponível para **ler**; a ida e volta da
exportação prova que ela também está completa para **escrever**. Como a
exportação é sempre exercitada, o self-test exige o ``python-docx``
mesmo quando a entrada é um TXT.
~~~~

*comentário, linha 1663*

~~~~text
Decodificar de fato é o que prova que o Pillow foi empacotado: sem
ele, ou sem o plugin do formato, isto dá zero.
~~~~

*comentário no fim da linha, linha 1668*

~~~~text
a seleção padrão da interface: sem as soluções
~~~~

*comentário no fim da linha, linha 1683*

~~~~text
falha aqui se as bibliotecas do Tcl/Tk não estiverem disponíveis
~~~~

*comentário, linha 1694*

~~~~text
ASCII puro, de propósito: o resultado precisa ser legível em qualquer
console, sem depender da code page.
~~~~

### `_print_utf8`

*docstring, linha 1709*

~~~~text
Imprime em UTF-8, com ``errors="replace"``, seja qual for a code page do console de quem chamou o .exe
(cp1252, cp437...): o ©, os acentos e as aspas das licenças saem inteiros, e um caractere que o destino não
suporta vira "?" em vez de derrubar a saída. Sem saída padrão (programa sem console), não há o que imprimir.
~~~~

*comentário no fim da linha, linha 1718*

~~~~text
uma saída trocada (um teste, um pipe estranho)
~~~~

*comentário, linha 1724*

~~~~text
O leitor fechou o pipe antes do fim (``--licenses | more``): termina em silêncio. Sem tratar, o executável
empacotado (sem console) abria a caixa "Unhandled exception in script" e ficava preso nela. A saída padrão
passa a apontar para o nada, para o descarregamento final do Python também não reclamar.
~~~~

### `_ascii`

*docstring, linha 1734*

~~~~text
O texto sem acentos, para a saída do self-test (legível em qualquer
console, sem depender da code page).
~~~~

### `run_self_test_pdf`

*docstring, linha 1743*

~~~~text
A exportação em PDF do ``--self-test`` (só com ``--self-test-pdf``):
converte ``path`` em 1 e em 2 colunas com o conversor **que aquele
executável tem**, e confere que saem PDFs.

Devolve 0 se converteu, 1 se falhou e 2 se não há conversor (a versão em
arquivo único, por exemplo, não o inclui): assim um script distingue
"indisponível" de "quebrado". ``output_dir`` guarda os PDFs para abrir e
olhar; sem ele, nada fica no disco.
~~~~

### `main`

*comentário, linha 1788*

~~~~text
Antes de qualquer escrita: sem isto, no .exe sem console, o resumo do
self-test e as mensagens do argparse não teriam para onde ir.
~~~~

## `gui_config.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Configuração e biblioteca de modelos do usuário, em ``%APPDATA%\ExerciseFormatter\``.

Parte pura da interface (como ``gui_model``): não conhece o Tkinter. Guarda

- ``config.json``, versionado pelo campo ``schema``: os arquivos recentes, as preferências de
  exportação e, **por modelo** (identificado pelo hash do arquivo, para invalidar tudo se o
  modelo mudar), a marcação do lugar das questões e os últimos valores dos campos;
- ``modelos\``: a biblioteca, cópias dos modelos (.docx/.dotx) que o usuário adicionou, com nome
  amigável. Remover da biblioteca apaga **só a cópia**, nunca o arquivo original do usuário.

Nada aqui derruba a janela: ler a configuração nunca levanta (um arquivo ausente, corrompido, de
outra versão ou de formato errado vira a configuração padrão, com a razão em ``problem``), e gravar
devolve falso, sem levantar, se a pasta não aceita escrita (a interface segue funcionando, só sem
lembrar).
~~~~

### `default_app_dir`

*docstring, linha 39*

~~~~text
``%APPDATA%\ExerciseFormatter`` (ou, sem ``APPDATA``, uma pasta oculta no perfil do usuário).
~~~~

### `file_hash`

*docstring, linha 48*

~~~~text
O SHA-256 do arquivo, que identifica um modelo: se ele mudar, a marcação guardada vale nada.
~~~~

### `ConfigStore`

*docstring, linha 62*

~~~~text
A configuração do usuário. ``load`` e ``save`` não levantam: ``problem`` diz o que deu errado
ao ler e ``writable`` se a última gravação funcionou.
~~~~

*comentário, linha 73*

~~~~text
--- leitura e gravação -------------------------------------------------------------------
~~~~

*comentário, linha 120*

~~~~text
--- recentes -----------------------------------------------------------------------------
~~~~

*comentário, linha 138*

~~~~text
--- preferências ---------------------------------------------------------------------------
~~~~

*comentário, linha 146*

~~~~text
--- o que se guarda por modelo (pelo hash do arquivo) ---------------------------------------
~~~~

### `ConfigStore.__init__`

*comentário no fim da linha, linha 71*

~~~~text
as gravações de mais de um fio não se pisam (``save``)
~~~~

### `ConfigStore.save`

*docstring, linha 102*

~~~~text
Grava a configuração. Pode ser chamada de mais de um fio (a leitura de um arquivo, em segundo plano,
grava os recentes): um ``Lock`` serializa as gravações, e o arquivo temporário tem nome único, para uma
gravação nunca pisar na outra (nem em outro processo).
~~~~

### `ConfigStore.add_recent`

*docstring, linha 127*

~~~~text
O arquivo vai para o topo da lista de recentes (sem repetir, no máximo ``MAX_RECENTS``).
~~~~

### `LibraryError`

*docstring, linha 163*

~~~~text
Falha de uso da biblioteca de modelos, com a mensagem pronta, em português.
~~~~

### `LibraryModel`

*comentário no fim da linha, linha 168*

~~~~text
o nome amigável: o nome do arquivo sem a extensão
~~~~

### `ModelLibrary`

*docstring, linha 173*

~~~~text
A pasta ``modelos`` do usuário. Sem permissão de escrita, listar funciona (vazio, se a pasta
não existe) e adicionar dá um erro amigável.
~~~~

### `ModelLibrary.add`

*docstring, linha 197*

~~~~text
Copia o modelo para a biblioteca com o nome dado. O original não é tocado.
~~~~

### `ModelLibrary.remove`

*docstring, linha 219*

~~~~text
Remove **só a cópia** da biblioteca. Nunca apaga o arquivo original do usuário.
~~~~

## `gui_controller.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
O controlador da interface: tudo o que a janela decide, sem Tkinter.

A janela (``gui.py``) é fina: desenha e repassa os eventos para cá. Aqui ficam o que foi
carregado (``ExamAssembly``), a tabela de exercícios e a seleção, o modelo de prova e o
fluxo dos quatro estados (o cartão de estado, a marcação do professor, os campos), as opções
de exportação, a decisão de habilitar o "Gerar" e a própria geração — com as **mesmas**
funções do núcleo que a CLI usa (``write_exam`` e ``write_exam_pdf`` com ``ModelSource``).

Camada de entrada, como o ``gui``: importa só de ``pipeline``, ``output`` e ``gui_model`` (mais
``gui_config``, a configuração do usuário). Sem Tkinter nem threads: as operações demoradas
(``load_file``, ``run_inspection``, ``generate``) são funções comuns, e a janela as roda num
fio de fundo; os testes as chamam direto.
~~~~

*comentário no fim da linha, linha 72*

~~~~text
os valores de ``ExportOptions.math``, na ordem de ``MATH_CHOICES``
~~~~

*comentário, linha 75*

~~~~text
Os campos do modelo, na ordem do formulário: (nome canônico, rótulo).
~~~~

*comentário, linha 102*

~~~~text
--- a tabela de exercícios ----------------------------------------------------------------------
~~~~

*comentário, linha 134*

~~~~text
--- o modelo ---------------------------------------------------------------------------------------
~~~~

*comentário, linha 186*

~~~~text
--- as opções de exportação -----------------------------------------------------------------------
~~~~

### `UserError`

*docstring, linha 95*

~~~~text
Falha esperada de uso, com título e mensagem prontos para a caixa de diálogo.
~~~~

### `PartRow`

*docstring, linha 107*

~~~~text
Uma parte de um exercício na lista do painel de detalhe: o enunciado (``position`` 0) ou uma
alternativa (1, 2…). ``available`` é a formatação que a parte tem (o que dá para tirar) e ``kept`` a
que continua indo para o Word.
~~~~

### `ModelCard`

*docstring, linha 139*

~~~~text
O cartão de estado do modelo. ``level`` colore o cartão; os booleanos dizem que botões
aparecem (ver os blocos que serão trocados, marcar o lugar, abrir o modelo no Word).
~~~~

### `InspectionOutcome`

*docstring, linha 155*

~~~~text
O que a inspeção em segundo plano devolve para a janela.
~~~~

### `run_inspection`

*docstring, linha 163*

~~~~text
Inspeciona o modelo (e confere a marcação guardada, se houver). Função comum, sem estado:
é o que a janela roda em segundo plano.
~~~~

### `ExportOptions`

*comentário no fim da linha, linha 194*

~~~~text
None (só com modelo): as colunas do modelo
~~~~

### `GeneratedFile`

*comentário no fim da linha, linha 205*

~~~~text
o número do documento de um JSON: a saída é amarrada a ele, não ao nome
~~~~

### `Controller`

*docstring, linha 224*

~~~~text
Tudo o que a janela decide. ``today`` é injetável para os testes.
~~~~

*comentário, linha 247*

~~~~text
--- preferências ---------------------------------------------------------------------------
~~~~

*comentário, linha 269*

~~~~text
--- assistente local (experimental) ----------------------------------------------------------
~~~~

*comentário, linha 314*

~~~~text
--- arquivos ---------------------------------------------------------------------------------
~~~~

*comentário, linha 361*

~~~~text
--- a tabela de exercícios e a seleção -----------------------------------------------------
~~~~

*comentário, linha 447*

~~~~text
--- a formatação por exercício (mantida da interface anterior) -------------------------------
~~~~

*comentário, linha 514*

~~~~text
--- o modelo ---------------------------------------------------------------------------------
~~~~

*comentário, linha 660*

~~~~text
--- os campos --------------------------------------------------------------------------------
~~~~

*comentário, linha 709*

~~~~text
--- avisos ----------------------------------------------------------------------------------
~~~~

*comentário, linha 733*

~~~~text
--- exportação -------------------------------------------------------------------------------
~~~~

### `Controller.__init__`

*comentário no fim da linha, linha 229*

~~~~text
o assistente local (experimental) começa sempre desligado
~~~~

*comentário no fim da linha, linha 230*

~~~~text
por que ele não pôde ser ligado, se não pôde
~~~~

*comentário no fim da linha, linha 242*

~~~~text
as imagens já decodificadas, por (arquivo, chave)
~~~~

*comentário no fim da linha, linha 243*

~~~~text
a habilidade (BNCC) de cada exercício, para o cabeçalho da questão
~~~~

### `Controller.assistant_model`

*docstring, linha 272*

~~~~text
O modelo do assistente: a variável de ambiente ou a preferência ``assistant_model``; ``None`` se nenhum está configurado.
~~~~

### `Controller.assistant_status`

*docstring, linha 278*

~~~~text
(disponível, motivo): há um modelo .gguf e um llama-server para ele? Sem isso a caixa da janela fica desabilitada.
~~~~

### `Controller.set_assistant`

*docstring, linha 283*

~~~~text
Liga ou desliga o assistente (vale para os arquivos abertos depois). Sem modelo configurado, fica desligado. Devolve o estado.
~~~~

### `Controller._arbiter`

*docstring, linha 296*

~~~~text
O árbitro do assistente, ou ``None`` (desligado, ou não deu para abrir: a leitura é a de sempre).
~~~~

### `Controller.close`

*docstring, linha 308*

~~~~text
Encerra o servidor do assistente, se este controlador o iniciou (e só ele).
~~~~

### `Controller.load_file`

*docstring, linha 317*

~~~~text
Roda o pipeline (demorado: a janela o chama em segundo plano) e acrescenta o arquivo à
sessão, ou o substitui se já estava nela. A falha vira ``UserError``, e o que já estava na
sessão continua lá.
~~~~

*comentário no fim da linha, linha 326*

~~~~text
qualquer falha do pipeline vira diálogo, nunca traceback
~~~~

*comentário no fim da linha, linha 331*

~~~~text
recarregado, o mesmo número pode ter outros exercícios nos mesmos índices
~~~~

### `Controller.select_statements_only`

*docstring, linha 394*

~~~~text
Só os enunciados: as soluções e os de tipo indefinido ficam de fora.
~~~~

### `Controller.export_rows`

*docstring, linha 404*

~~~~text
Os exercícios que saem, na ordem de saída: (posição, ref, rótulo).
~~~~

### `Controller.detail_segments`

*docstring, linha 418*

~~~~text
O detalhe do exercício como segmentos (texto e imagens, na ordem).
~~~~

### `Controller.file_detail_segments`

*docstring, linha 423*

~~~~text
O texto introdutório do arquivo e os elementos de página retirados, como segmentos.
~~~~

### `Controller.rendered_image`

*docstring, linha 432*

~~~~text
A imagem ``key`` do arquivo ``number``, pronta para a tela, ou ``None`` se não der (sem
Pillow, formato desconhecido, dado corrompido): a tela escreve o texto no lugar. Decodifica
uma vez por arquivo carregado.
~~~~

### `Controller.set_skill`

*docstring, linha 453*

~~~~text
A habilidade (BNCC) do exercício, que vai no cabeçalho da questão **se o modelo tem esse espaço**
(um parágrafo de cabeçalho com parênteses ou um rótulo "H:"). Vazia por padrão.
~~~~

### `Controller.has_skill_slot`

*docstring, linha 462*

~~~~text
O modelo escolhido tem o cabeçalho da questão (e portanto o espaço da habilidade)?
~~~~

### `Controller.parts`

*docstring, linha 468*

~~~~text
As partes do exercício (enunciado e alternativas), com a formatação de cada uma.
~~~~

### `Controller.toggle_part_formatting`

*docstring, linha 482*

~~~~text
Inverte um controle de uma parte (enunciado ou alternativa); devolve se algo mudou.
~~~~

### `Controller.apply_part_formatting`

*docstring, linha 488*

~~~~text
A ação em lote: põe os controles de ``states`` (nome -> mantém) em partes dos exercícios
``refs``: ``"statement"`` (o enunciado de cada um), ``"alternatives"`` (todas as alternativas de cada
um) ou ``"all"``. Só onde a parte tem aquela formatação (nada se acrescenta). Devolve quantos
controles mudaram.
~~~~

### `Controller.set_model`

*docstring, linha 527*

~~~~text
Escolhe o modelo (ou nenhum). Recupera a marcação e os valores dos campos guardados para
**este arquivo** (pelo hash): um modelo que mudou começa do zero. A inspeção vem depois,
em segundo plano (``run_inspection`` e ``accept_inspection``).
~~~~

### `Controller.accept_inspection`

*docstring, linha 554*

~~~~text
A inspeção terminou (a janela a rodou em segundo plano): guarda o resultado. Uma marcação
guardada que não vale mais é descartada, com o aviso na própria inspeção.
~~~~

### `Controller.card`

*docstring, linha 575*

~~~~text
O cartão de estado, com o texto de cada um dos quatro estados.
~~~~

### `Controller.removed_summaries`

*docstring, linha 611*

~~~~text
Os blocos que o modelo perde (resumo de 60 caracteres cada).
~~~~

### `Controller.list_blocks`

*docstring, linha 625*

~~~~text
Todos os blocos do corpo do modelo, para o diálogo de marcação (lê o arquivo: demorado).
~~~~

### `Controller.set_mark`

*docstring, linha 635*

~~~~text
Guarda a marcação do professor, depois de conferi-la contra o modelo (erro em português
se o caminho não existe). A marcação fica na sessão e no ``config.json``, por modelo.
~~~~

### `Controller.enabled_fields`

*docstring, linha 663*

~~~~text
Os campos que o modelo **realmente** contém (do corpo, de qualquer cabeçalho ou rodapé).
~~~~

### `Controller.field_values`

*docstring, linha 680*

~~~~text
Os valores a usar na geração: só os dos campos que o modelo tem, com a data de hoje
(``auto``) se a caixa estiver marcada.
~~~~

### `Controller._remember_model`

*docstring, linha 693*

~~~~text
Guarda a marcação e os campos deste modelo no config.json (por hash).
~~~~

### `Controller.warnings`

*docstring, linha 712*

~~~~text
O painel de avisos: o que a leitura dos arquivos e a inspeção do modelo dizem, e o que a
última geração avisou.
~~~~

### `Controller.planned_files`

*docstring, linha 766*

~~~~text
Os arquivos que o "Gerar" gravaria agora.
~~~~

### `Controller._json_names`

*docstring, linha 782*

~~~~text
O nome do JSON de cada documento, na ordem dos documentos: o nome-base da origem, e
``_2``, ``_3``… quando outro documento (de outra pasta) já tomou o nome (em minúsculas no Windows, onde
``Prova.json`` e ``prova.json`` são o mesmo arquivo). Determinístico, e nunca repete um nome.
~~~~

### `Controller.can_generate`

*docstring, linha 800*

~~~~text
Pode gerar? Se não, a razão, em português (a janela a mostra e desabilita o botão).
~~~~

### `Controller.generate`

*docstring, linha 839*

~~~~text
Grava os formatos pedidos, com as **mesmas** funções do núcleo que a CLI usa. Demorado:
a janela o roda em segundo plano. A falha vira ``UserError``.
~~~~

## `gui_dialogs.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Diálogos da interface. A janela os chama por esta classe (``Dialogs``), e os testes e o
autoteste sem janela trocam por ``ScriptedDialogs``, que responde sem mostrar nada (nenhum diálogo
modal pode travar um teste).

Teclado: Enter confirma e Esc cancela em todos os diálogos próprios; o Tab percorre os controles.
~~~~

### `MarkChoice`

*docstring, linha 24*

~~~~text
A escolha do professor no diálogo "Marcar onde inserir".
~~~~

### `Dialogs`

*comentário, linha 37*

~~~~text
--- os padrões do sistema -----------------------------------------------------------------
~~~~

*comentário, linha 57*

~~~~text
--- os diálogos do modelo --------------------------------------------------------------------
~~~~

### `Dialogs.show_blocks`

*docstring, linha 68*

~~~~text
A lista (só leitura) dos blocos do modelo que serão substituídos.
~~~~

### `Dialogs.mark_dialog`

*docstring, linha 85*

~~~~text
"Marcar onde inserir": os blocos do modelo (os candidatos sugeridos primeiro, com ★) e o
modo: antes, depois ou substituir (com "até" para uma faixa de blocos de nível superior).
~~~~

### `Dialogs.explicit_marker_dialog`

*docstring, linha 149*

~~~~text
O diálogo do estado ``needs_explicit_marker``: devolve ``open`` (abrir o modelo no Word),
``retry`` (verificar de novo) ou ``cancel``.
~~~~

### `_blocks_tree`

*docstring, linha 176*

~~~~text
A tabela de blocos (caminho, tipo, estilo e trecho), dentro de um quadro com rolagem.
~~~~

### `ScriptedDialogs`

*docstring, linha 202*

~~~~text
Responde sem mostrar nada: para os testes e para o autoteste sem janela. ``answers`` mapeia o
nome do diálogo (``open_file``, ``choose_directory``, ``confirm``, ``ask_text``, ``mark_dialog``,
``explicit_marker_dialog``) para o valor, ou para uma lista de valores (um por chamada). Tudo
o que foi chamado fica em ``calls``; um diálogo sem resposta combinada falha, em vez de
travar.
~~~~

## `gui_model.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Lógica pura da interface gráfica: dados do JSON -> o que aparece na tela.

Este módulo não importa Tkinter nem nada do pacote: recebe o dicionário que
``pipeline.json_export.document_to_dict`` produz e devolve linhas já prontas
para exibir (texto, rótulos, cores). Separá-lo do código de eventos
(``gui.py``) permite testar tudo isso sem abrir uma janela.

Nada aqui altera o conteúdo do documento: as prévias de uma linha existem só
para caber numa linha da árvore, e o texto completo de cada item está sempre
disponível em ``full_text``/``detail`` — nada é truncado sem que dê para ver
o original.
~~~~

*comentário, linha 24*

~~~~text
Equação e imagem não são texto. A equação aparece como marcador (a
matemática não é renderizada nesta versão); a imagem é desenhada de fato, e
o marcador dela só é usado quando não dá para desenhar.
~~~~

*comentário, linha 31*

~~~~text
Pillow é dependência só da interface gráfica (extra "gui"), e ainda assim
opcional: sem ela a tela continua funcionando e escreve "[imagem]" no lugar
da figura. Quem usa a biblioteca ou a CLI não precisa dela.
~~~~

*comentário, linha 39*

~~~~text
Maior lado, em pixels, com que uma imagem é desenhada no texto. A lista real
tem frações de 15x37 px e uma foto de 339x660: sem um teto, a foto tomaria a
tela inteira dentro do fluxo do texto. Imagem menor que isso não é ampliada.
~~~~

*comentário, linha 44*

~~~~text
Tamanho máximo da prévia de uma linha da árvore.
~~~~

*comentário, linha 56*

~~~~text
Fundos claros com texto escuro, para que a linha continue legível.
~~~~

*comentário, linha 63*

~~~~text
Um indicador que não depende da cor da linha: quando a linha é selecionada, a cor de fundo some, e os
traços cheios ainda dizem o nível (três, dois ou um).
~~~~

*comentário, linha 85*

~~~~text
O tipo de seção do exercício (só PDF): o enunciado, o padrão, não aparece; uma
solução e um indefinido ganham a marca na coluna "Tipo". A solução vem
desmarcada em "Incluir" (o usuário pode marcá-la); o indefinido, não.
~~~~

*comentário, linha 288*

~~~~text
A mensagem que o parser (``parsing/docx_parser.py``) grava para cada
sobrescrito/subscrito que o extrator **deduziu** de texto deslocado. Este
módulo é puro e não importa o parser, então o começo da mensagem é repetido
aqui; ``test_gui_issue_summary.py`` confere, com o pipeline de verdade, que
os dois não divergem.
~~~~

*comentário, linha 298*

~~~~text
A mensagem que o parser grava para cada trecho de fórmula de um PDF (fonte
de matemática ou alfabeto matemático do Unicode) — até 96 num exercício de
uma apostila real. Mesmo cuidado da anterior: o começo é repetido aqui, e
``test_gui_issue_summary.py`` confere contra o parser.
~~~~

*comentário, linha 305*

~~~~text
Os tipos de mensagem que se repetem uma vez por trecho, e a frase que os
resume.
~~~~

*comentário, linha 312*

~~~~text
A partir de quantas mensagens repetidas a árvore resume. Com uma ou duas,
a mensagem inteira (que diz qual trecho é) cabe na célula e informa mais
que um número.
~~~~

*comentário, linha 348*

~~~~text
--- elementos repetidos de página retirados do texto (PDF) -----------------
~~~~

*comentário, linha 350*

~~~~text
Os mesmos rótulos que ``pipeline/messages.py`` usa na linha de aviso da CLI;
este módulo é puro e não importa o pacote, e
``test_gui_architecture.py`` confere que os dois não divergem.
~~~~

*comentário, linha 596*

~~~~text
O sufixo existe porque a origem pode ser um ``.docx``: sem ele, o nome
sugerido seria o do próprio arquivo aberto, e o diálogo de salvar ofereceria
sobrescrever a prova original.
~~~~

*comentário, linha 615*

~~~~text
As opções do controle de colunas da tela. Ficam aqui, e não no ``gui.py``,
porque o texto que o usuário lê e o número que ele significa são decisão,
não evento — e assim dá para conferir os dois sem abrir janela.
~~~~

*comentário, linha 641*

~~~~text
--- fórmulas e figuras recortadas de um PDF, na exportação --------------------
~~~~

*comentário, linha 643*

~~~~text
As opções do controle de fórmulas e o valor de ``docx_writer.MathDisplay``
que cada uma escolhe (este módulo é puro: devolve o texto do valor, e o
``gui.py`` monta o layout).
~~~~

*comentário, linha 673*

~~~~text
--- formatação por item, para a exportação em Word -----------------------
~~~~

*comentário, linha 675*

~~~~text
As formatações que um item pode deixar de levar ao Word. São os mesmos nomes
que o gerador aceita para remover (``docx_writer.FORMATTING_FIELDS``). As três
primeiras são campos booleanos do bloco de texto no JSON; as duas últimas são
os dois valores de ``vertical_align`` que não são "na linha" — um campo só no
JSON, porque um trecho não é sobrescrito e subscrito ao mesmo tempo, mas um
controle para cada um, porque um item pode ter os dois em trechos diferentes.
~~~~

*comentário, linha 689*

~~~~text
A sigla de cada formatação, para a lista compacta das partes de um exercício ("N I": negrito e itálico).
~~~~

*comentário, linha 699*

~~~~text
Como cada controle aparece numa célula da árvore. O Treeview não tem caixa
de seleção nativa, e uma célula não pode ser acinzentada sozinha (a cor é da
linha inteira, que já mostra a confiança): o estado vai no próprio símbolo.
O desabilitado é um quadrado **pontilhado** — continua visível, e não se
confunde com uma caixa vazia que dá para marcar.
~~~~

*comentário, linha 708*

~~~~text
Um item de exercício, por posição (a partir de 0): o enunciado é
``(exercício, None)`` e cada alternativa ``(exercício, alternativa)``. É a
mesma chave que o gerador de Word recebe.
~~~~

*comentário, linha 861*

~~~~text
--- prova montada com exercícios de vários arquivos ------------------------
~~~~

*comentário, linha 863*

~~~~text
Um exercício da sessão: (documento, exercício). O documento é um número que
a sessão dá a cada arquivo ao recebê-lo e não reaproveita — remover um
arquivo não muda a identidade dos outros, o que um índice na lista mudaria.
~~~~

### `ConfidenceStyle`

*docstring, linha 50*

~~~~text
Cores de uma linha, escolhidas pela confiança do exercício.
~~~~

### `exercise_type_cell`

*docstring, linha 93*

~~~~text
O texto da coluna "Tipo": o tipo do exercício e, se não é um enunciado, o
tipo de seção entre parênteses.
~~~~

### `block_text`

*docstring, linha 101*

~~~~text
Texto de um bloco do JSON. Uma equação vira um marcador; um tipo de
bloco desconhecido também aparece, em vez de sumir.
~~~~

### `blocks_text`

*docstring, linha 115*

~~~~text
Texto de uma lista de blocos, na ordem. Os separadores entre parágrafos
    já são blocos de texto (``"
"``).
~~~~

### `preview`

*docstring, linha 122*

~~~~text
Versão de uma linha de ``text``: quebras e espaços repetidos viram um
espaço, e o que passar de ``limit`` é cortado com reticências.

É só para caber numa linha da árvore; o texto completo continua no
``full_text`` do item.
~~~~

### `ImageSegment`

*docstring, linha 144*

~~~~text
O lugar de uma imagem dentro do texto.

``key`` aponta para os bytes em ``DocumentView.images``. A tela desenha a
imagem ali; se não conseguir (sem Pillow, formato desconhecido, dado
corrompido), escreve ``placeholder`` no lugar — o mesmo ``[imagem]`` de
antes, e nada quebra.
~~~~

### `blocks_segments`

*docstring, linha 160*

~~~~text
Os blocos do JSON como segmentos, preservando a posição das imagens.

Trechos de texto vizinhos são juntados; uma imagem vira um segmento
próprio. É o que permite desenhar a figura no lugar dela, em vez de um
texto substituto.
~~~~

### `segments_text`

*docstring, linha 186*

~~~~text
O texto dos segmentos, com cada imagem como o seu ``placeholder``.

É o que se mostra quando não dá para desenhar — e o que os testes de
conteúdo comparam.
~~~~

### `RenderedImage`

*docstring, linha 199*

~~~~text
Uma imagem pronta para a tela: PNG já no tamanho de exibição.

Sai daqui como **bytes PNG** de propósito: assim o Tkinter entra só na
hora de criar o ``PhotoImage``, e toda a decodificação e o
redimensionamento continuam testáveis sem abrir janela.
~~~~

### `display_size`

*docstring, linha 214*

~~~~text
Tamanho de exibição de uma imagem ``width`` x ``height``.

No máximo ``max_side`` no maior lado, mantendo a proporção. Uma imagem
menor que isso **não é ampliada**: uma fração de 15x37 continua 15x37, e
só a foto grande é reduzida.
~~~~

### `render_image`

*docstring, linha 231*

~~~~text
Decodifica ``data`` e devolve um PNG no tamanho de exibição.

Devolve ``None`` quando não dá — sem Pillow instalado, formato que ele
não conhece, dado corrompido. A tela então escreve ``[imagem]``, como
antes: nunca uma exceção.
~~~~

*comentário, linha 241*

~~~~text
Uma imagem enorme (a "bomba de descompressão" do Pillow) não pode ser decodificada para a tela: o
aviso do Pillow, que ele dá antes do erro, já vale como recusa.
~~~~

### `_render`

*comentário, linha 259*

~~~~text
JPEG em CMYK, por exemplo, não pode ser gravado como PNG direto.
~~~~

### `ChildRow`

*docstring, linha 277*

~~~~text
Uma parte de um exercício (enunciado ou alternativa).
~~~~

*comentário, linha 283*

~~~~text
Que formatação existe em algum bloco de texto desta parte (nomes de
``FORMATTING_FIELDS``). É o que decide se o controle fica clicável.
~~~~

### `summarize_issues`

*docstring, linha 319*

~~~~text
Os problemas de um exercício para a célula da árvore, resumindo só o
que é claramente **repetição do mesmo tipo** de mensagem.

Hoje há dois tipos assim, os dois com uma mensagem por trecho: a marca
de sobrescrito/subscrito inferida por heurística (20 num exercício de
química) e o trecho em fonte matemática de um PDF (96 num exercício de
uma apostila). Cada tipo vira uma frase só com a contagem, no lugar da
primeira ocorrência; as demais mensagens ficam como estão, na mesma
ordem. Um exercício com problemas variados não colapsa: cada mensagem
diferente continua na lista. Nada aqui altera ``issues``, que guarda uma
entrada por trecho — e o painel de detalhe mostra todas.
~~~~

### `page_ranges`

*docstring, linha 366*

~~~~text
As páginas em faixas: ``[1, 2, 3, 5, 7, 8]`` vira ``"1–3, 5, 7–8"``.
~~~~

### `discarded_lines`

*docstring, linha 383*

~~~~text
Uma linha por elemento retirado (as entradas de
``discarded_page_elements`` do JSON): o tipo, a contagem, o exemplo — e a
forma normalizada, quando é diferente dele — e as páginas.
~~~~

### `ExerciseRow`

*comentário no fim da linha, linha 411*

~~~~text
texto completo do exercício, para o painel de detalhe
~~~~

*comentário no fim da linha, linha 413*

~~~~text
enunciado, solução ou indefinido (valor do JSON)
~~~~

### `ExerciseRow.issues_text`

*docstring, linha 417*

~~~~text
Os problemas como a coluna "Problemas" da árvore os mostra, com a
repetição resumida (``summarize_issues``). ``issues`` e o painel de
detalhe continuam com uma entrada por problema.
~~~~

### `DocumentView`

*comentário, linha 433*

~~~~text
Os bytes de cada imagem física, pela chave usada em ``ImageSegment``.
São os mesmos do JSON, já decodificados do base64.
~~~~

*comentário, linha 436*

~~~~text
Os elementos repetidos de página retirados do texto, uma linha cada
(``discarded_lines``), e o detalhe do arquivo: o preâmbulo seguido
dessa lista — o que o painel de detalhe mostra quando a linha do
arquivo é selecionada.
~~~~

### `_exercise_detail_segments`

*docstring, linha 464*

~~~~text
O detalhe do exercício como segmentos, para que as imagens apareçam no
lugar delas. ``ExerciseRow.detail`` é o texto destes mesmos segmentos: há
uma fonte de verdade só.
~~~~

### `summary_text`

*docstring, linha 513*

~~~~text
Resumo de uma linha: quantos exercícios e como se distribuem pela
confiança.
~~~~

### `build_view`

*docstring, linha 524*

~~~~text
Monta o que a tela mostra a partir do dicionário do JSON.

``show_numbering_hint`` é verdadeiro para um DOCX sem nenhum exercício
reconhecido — o caso típico de numeração automática do Word —, e é a tela
que decide como exibir a dica.
~~~~

### `_decode_images`

*docstring, linha 558*

~~~~text
Os bytes de cada imagem, do base64 do JSON. Uma entrada ilegível é
ignorada: a tela cai no ``[imagem]`` em vez de falhar.
~~~~

### `count_blocks`

*docstring, linha 571*

~~~~text
Quantos blocos de um tipo há no documento (preâmbulo, enunciados e
alternativas).
~~~~

### `default_export_name`

*docstring, linha 590*

~~~~text
Nome sugerido para o JSON exportado: o do arquivo de origem, com a
extensão trocada por ``.json``.
~~~~

### `default_word_name`

*docstring, linha 603*

~~~~text
Nome sugerido para o Word gerado a partir de ``source_path``.
~~~~

### `default_pdf_name`

*docstring, linha 609*

~~~~text
Nome sugerido para o PDF gerado a partir de ``source_path``: o mesmo
do Word, com outra extensão.
~~~~

### `columns_from_choice`

*docstring, linha 622*

~~~~text
Número de colunas correspondente a uma opção do controle.

Este módulo é puro (não importa nada do pacote), então ele devolve o
número e não um ``ExamLayout``: quem monta o layout é o ``gui.py``, com
este número na mão.

Uma opção desconhecida é erro, e não um palpite silencioso por uma
coluna: significaria que a tela e este módulo saíram de sincronia.
~~~~

### `math_from_choice`

*docstring, linha 661*

~~~~text
O valor de ``MathDisplay`` de uma opção do controle de fórmulas. Uma
opção desconhecida é erro, como em ``columns_from_choice``.
~~~~

### `formatting_in`

*docstring, linha 715*

~~~~text
Que formatação aparece em algum bloco de texto de ``blocks``.

Só texto conta: equação e imagem não têm negrito, itálico nem tachado
(o sobrescrito de uma equação é da própria equação, e não um controle).
~~~~

### `FormattingChoices`

*docstring, linha 735*

~~~~text
O estado dos controles de formatação de um documento, e a cascata do
exercício para as suas partes.

Cada parte (enunciado, alternativa) tem um controle por formatação. Ele
só fica **clicável** se a parte tem aquela formatação em algum bloco — o
que não existe não pode ser removido, e nada aqui acrescenta formatação.
Um controle clicável começa **marcado** (mantém a formatação): quem não
mexer em nada exporta como sempre.

O controle do exercício é uma **ação em lote**, não um vínculo: clicá-lo
inverte o estado dele e aplica esse estado a todas as partes em que o
controle é clicável. Depois disso cada parte pode ser reajustada sozinha,
e o ajuste vale até o próximo clique no exercício, que o sobrescreve. O
controle do exercício mostra o estado do último clique nele — não há
estado "misto".
~~~~

*comentário, linha 773*

~~~~text
--- partes (enunciado e alternativas) ---
~~~~

### `FormattingChoices.part_key`

*docstring, linha 768*

~~~~text
A chave da parte na ``position`` da árvore: 0 é o enunciado, e as
alternativas vêm depois, na ordem.
~~~~

### `FormattingChoices.toggle`

*docstring, linha 782*

~~~~text
Inverte o controle de uma parte. Um controle indisponível não
muda; devolve se algo mudou.
~~~~

### `FormattingChoices.set_part`

*docstring, linha 800*

~~~~text
Põe o controle de uma parte num estado (mantém ou tira a formatação), em vez de invertê-lo:
é o que as ações em lote precisam. Um controle indisponível não muda; devolve se algo mudou.
~~~~

### `FormattingChoices.parts_of`

*docstring, linha 812*

~~~~text
As partes do exercício, na ordem: o enunciado e as alternativas.
~~~~

### `FormattingChoices.toggle_exercise`

*docstring, linha 825*

~~~~text
Inverte o controle do exercício e aplica o novo estado a todas as
partes em que ele é clicável — sobrescrevendo ajustes individuais.
~~~~

### `FormattingChoices.strip_formatting`

*docstring, linha 851*

~~~~text
O que **não** deve ir para o Word, por parte — no formato que o
gerador recebe. Partes em que nada foi desmarcado ficam de fora: sem
nenhum ajuste, o resultado é vazio e a exportação sai como sempre.
~~~~

### `ExamAssembly`

*docstring, linha 874*

~~~~text
Os arquivos processados na sessão, o que entra na prova e em que ordem.

Cada arquivo é um grupo próprio: dois "Exercício 1" de arquivos
diferentes são ``(1, 0)`` e ``(2, 0)``, e nada os confunde. Um exercício
novo entra **incluído**. A ordem de exportação é uma lista só, que o
usuário reordena; ela guarda também os exercícios excluídos, fora de
vista, para que desmarcar e remarcar "Incluir" devolva o exercício ao
lugar em que estava, em vez de mandá-lo para o fim.

O preâmbulo de cada arquivo tem o seu próprio "Incluir", marcado por
padrão; os incluídos abrem a prova, na ordem dos arquivos na navegação.

Processar de novo um arquivo que já está na sessão o **substitui**: ele
volta como novo (tudo incluído, formatação toda mantida), no mesmo lugar
da navegação, com os exercícios no fim da ordem de exportação.
~~~~

### `ExamAssembly.add`

*docstring, linha 902*

~~~~text
Acrescenta um arquivo processado e devolve o número dele.
~~~~

*comentário, linha 916*

~~~~text
A solução vem desmarcada: quem quer a lista de soluções marca.
~~~~

### `ExamAssembly.find`

*docstring, linha 933*

~~~~text
O arquivo da sessão com esse caminho, se houver.
~~~~

### `ExamAssembly.toggle_preamble`

*docstring, linha 969*

~~~~text
Inverte o "Incluir" do preâmbulo. Sem preâmbulo, nada muda.
~~~~

### `ExamAssembly.export_order`

*docstring, linha 984*

~~~~text
Os exercícios que vão para o Word, na ordem em que vão.
~~~~

### `ExamAssembly._move`

*docstring, linha 995*

~~~~text
Troca ``ref`` de lugar com o vizinho **visível** (incluído) na
direção ``step``. Os excluídos no caminho não contam como posição.
~~~~

### `ExamAssembly.included_preambles`

*docstring, linha 1010*

~~~~text
Os arquivos cujo preâmbulo abre a prova, na ordem da navegação.
~~~~

### `ExamAssembly.has_content`

*docstring, linha 1015*

~~~~text
Há algo a exportar: um exercício incluído ou um preâmbulo incluído.
~~~~

### `ExamAssembly.order_label`

*docstring, linha 1020*

~~~~text
A linha de um exercício na lista de ordem: o número que ele terá na
prova, o identificador de origem e o arquivo de onde veio.
~~~~

### `ExamAssembly.strip_formatting`

*docstring, linha 1029*

~~~~text
As escolhas de formatação de cada arquivo, traduzidas para a
posição de cada exercício **na prova montada** — a chave que o
gerador recebe. Exercícios excluídos não entram.
~~~~

### `default_combined_word_name`

*docstring, linha 1045*

~~~~text
Nome sugerido para o Word exportado: o de sempre com um arquivo só, e
um nome de prova montada quando há mais de um.
~~~~

### `default_combined_pdf_name`

*docstring, linha 1054*

~~~~text
Nome sugerido para o PDF exportado, com a mesma regra do Word.
~~~~

## `gui_selftest.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
``--gui-selftest``: percorre o fluxo inteiro da interface, sem mostrar a janela e sem diálogo modal.

A janela é montada e fica oculta; os diálogos são trocados por um respondedor (``ScriptedDialogs``) e
as tarefas em segundo plano rodam no mesmo fio (``ImmediateRunner``), de modo que o resultado é
determinístico. Tudo acontece numa pasta temporária (configuração, biblioteca de modelos, prova,
modelos e saída); nada do usuário é lido nem gravado. A prova e os modelos são gerados por código.

Os passos: carregar um TXT, escolher exercícios, gerar sem modelo, um modelo com marcador e campos,
um modelo detectado, um modelo que pede a marcação (negada e depois feita), um modelo que pede o
marcador explícito (cancelado), a biblioteca de modelos, a troca de abas (que não cria controle nenhum) e a
lembrança das escolhas numa nova sessão.
O código de saída é 0 se todos passaram e 1 se algum falhou (a linha ``FALHOU`` diz qual).
~~~~

### `_build_models`

*docstring, linha 82*

~~~~text
Os modelos de teste, um por estado: marcador, posição detectada, pede a marcação, pede o marcador.
~~~~

### `_build_formatted_exam`

*docstring, linha 120*

~~~~text
Uma prova em Word com formatação: o enunciado do exercício 1 em negrito e a alternativa b) em itálico.
~~~~

### `_explicit`

*docstring, linha 135*

~~~~text
Os valores de ``w:b``/``w:i`` escritos nos runs do parágrafo (sem o marcador), na ordem.
~~~~

### `_docx_text`

*docstring, linha 148*

~~~~text
O texto bruto das partes do .docx (corpo, cabeçalhos, rodapés).
~~~~

### `_check_close_with_a_running_task`

*docstring, linha 155*

~~~~text
Uma janela à parte, com o executor de fundo de verdade: a leitura fica presa, a janela fecha, a leitura
termina com erro **depois** do fechamento. Nenhum callback pode chegar a um widget que já não existe.
~~~~

*comentário no fim da linha, linha 175*

~~~~text
o fio termina e tenta devolver o resultado
~~~~

### `_walk`

*docstring, linha 184*

~~~~text
O fluxo. Devolve a lista dos passos que passaram; o primeiro que falha levanta.
~~~~

*comentário, linha 209*

~~~~text
1. carregar o arquivo e escolher os exercícios
~~~~

*comentário no fim da linha, linha 213*

~~~~text
o texto introdutório também sai: sem ele, nada está marcado
~~~~

*comentário, linha 250*

~~~~text
4. modelo com a posição detectada, depois marcada pelo professor
~~~~

*comentário, linha 263*

~~~~text
5. modelo que pede a marcação: negada, depois feita
~~~~

*comentário no fim da linha, linha 265*

~~~~text
a inspeção abre o diálogo; a resposta é cancelar
~~~~

*comentário, linha 274*

~~~~text
6. modelo que pede o marcador explícito: cancelado, depois "verificar de novo"
~~~~

*comentário no fim da linha, linha 280*

~~~~text
"retry": inspeciona de novo (o modelo não mudou) e pergunta outra vez
~~~~

*comentário, linha 299*

~~~~text
7b. a formatação por parte: tirar o negrito do enunciado e conferir no Word gerado
~~~~

*comentário, linha 319*

~~~~text
7c. a troca de abas só mostra e esconde páginas já montadas: nenhum controle é criado ao mostrar
~~~~

*comentário no fim da linha, linha 326*

~~~~text
o evento da troca de aba entra na fila: só o update o entrega
~~~~

*comentário, linha 332*

~~~~text
7d. "Ler arquivo" duas vezes seguidas, com a primeira leitura ainda em andamento: só uma tarefa roda
~~~~

*comentário, linha 345*

~~~~text
7e. fechar a janela com uma tarefa em andamento: nada levanta, nenhum fio segura o processo
~~~~

*comentário, linha 349*

~~~~text
8. o que foi lembrado vale para uma nova sessão
~~~~

### `run_gui_selftest`

*docstring, linha 364*

~~~~text
Roda o fluxo e imprime uma linha (ASCII, legível em qualquer console). 0 se tudo passou, 1 se não.
~~~~

## `gui_theme.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Aparência da interface: tema (sv-ttk, o Sun Valley, claro ou escuro), DPI e fontes.

O tema é o **sv-ttk** (licença MIT, ~50 KB, só Tcl e PNG, funciona com o Tk 9 do projeto), uma
dependência opcional do extra ``gui``. Sem ele, a janela funciona com o tema ``clam`` do ttk e a
fonte Segoe UI: nada quebra, só fica mais simples. O modo (claro ou escuro) segue o do Windows
(``AppsUseLightTheme``, no registro) quando a preferência é "automático".

Não conhece a lógica do programa: só desenha.
~~~~

*comentário no fim da linha, linha 26*

~~~~text
a pausa antes da segunda tentativa de carregar o sv-ttk
~~~~

*comentário no fim da linha, linha 29*

~~~~text
o campo de texto barato de desenhar (ver ``_plain_entry_style``)
~~~~

*comentário no fim da linha, linha 30*

~~~~text
(fundo, borda, borda com foco, fundo desabilitado)
~~~~

*comentário, linha 156*

~~~~text
As cores do cartão de estado e do texto de apoio, por modo (não existem no tema).
~~~~

### `enable_dpi_awareness`

*docstring, linha 37*

~~~~text
Liga o suporte a alta resolução no Windows (antes de criar a janela). Sem efeito fora do
Windows e nunca levanta.
~~~~

### `windows_prefers_dark`

*docstring, linha 55*

~~~~text
O Windows está no modo escuro para aplicativos? (``AppsUseLightTheme`` = 0).
~~~~

### `resolve_mode`

*docstring, linha 71*

~~~~text
``"light"`` ou ``"dark"`` para a escolha do usuário (automático segue o Windows).
~~~~

### `theme_note`

*docstring, linha 84*

~~~~text
O aviso discreto de qual tema ficou, se a janela caiu no ``clam`` por falha de carregamento; vazio se o
tema é o escolhido.
~~~~

### `_set_sv_theme`

*docstring, linha 91*

~~~~text
Carrega o sv-ttk. O Tcl às vezes não consegue ler o ``sv.tcl`` ("couldn't read file ... No error", no
Windows, em ~7% das aberturas em sequência): um ``TclError`` tem **uma** nova tentativa, depois de uma pausa
curta; só se ela também falhar o erro sobe, e a janela fica no ``clam``.
~~~~

### `apply_theme`

*docstring, linha 103*

~~~~text
Aplica o tema (sv-ttk, ou ``clam`` sem ele) e as fontes; devolve o modo (``light``/``dark``).
~~~~

*comentário no fim da linha, linha 112*

~~~~text
um tema que não carrega não pode impedir a janela
~~~~

### `_plain_entry_style`

*docstring, linha 131*

~~~~text
O estilo ``Plain.TEntry``: o campo de texto do sv-ttk é uma imagem esticada e o desenho custa **por largura**
(~0,4 ms por caractere de largura: um campo largo leva 20 a 35 ms, e a aba com sete deles, 150 ms a cada troca).
Aqui o campo vem do ``clam`` (um retângulo com borda), uns 20 vezes mais barato, nas cores do tema. Sem o
sv-ttk (o tema já é o ``clam``) não há o que trocar.
~~~~

*comentário no fim da linha, linha 142*

~~~~text
já existe neste tema (o ``Style`` guarda os elementos por tema): vale o que está lá
~~~~

*comentário no fim da linha, linha 152*

~~~~text
sem o campo barato o ``TEntry`` do tema continua valendo
~~~~

### `card_colors`

*docstring, linha 164*

~~~~text
(fundo, texto) do cartão para o nível dado.
~~~~

## `gui_tooltip.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Ajuda ao passar o mouse (tooltip), em Tk puro, sem dependência nova.

Um pequeno retângulo com o texto de ajuda aparece perto do controle depois de ``DELAY`` ms parado em cima
dele, e some ao sair, ao clicar ou ao perder o foco. Funciona em qualquer widget (ttk ou tk), inclusive nos
desabilitados (a ajuda de um controle desabilitado explica por que ele está assim). O tooltip é uma janela
sem borda do sistema; o texto quebra em ``WRAP`` pixels.
~~~~

*comentário no fim da linha, linha 13*

~~~~text
ms parado em cima do controle antes de mostrar
~~~~

### `Tooltip.show`

*docstring, linha 51*

~~~~text
Mostra a ajuda agora (o agendado por ``<Enter>`` chama isto).
~~~~

### `attach`

*docstring, linha 82*

~~~~text
Põe a ajuda em ``widget`` (uma só por widget: ``widget.tooltip``).
~~~~

## `patterns.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Padrões (regex) usados para identificar marcadores de exercícios e
alternativas em texto puro.

Módulo neutro: não pertence a ``parsing/`` nem a ``extraction/`` porque as
duas camadas precisam dele. ``parsing`` os usa para segmentar e interpretar
o texto (``exercise_segmenter.py``, ``exercise_parser.py``, e, por elas,
``docx_parser.py``); ``extraction`` os usa para remontar parágrafo de PDF
(``extraction/pdf_reflow.py``) — a extração de PDF precisa saber onde um
novo exercício/alternativa começa para não juntar linhas que não
pertencem ao mesmo parágrafo, e ``extraction`` não pode importar de
``parsing`` (regra de arquitetura verificada em
``tests/unit/test_extraction_architecture.py``). Por isso os padrões
moraram aqui desde o início, fora das duas: evita duplicar os regex e
evita o import proibido.

Isolados da lógica de segmentação/parsing para facilitar ajustes e
extensão (ex.: novos formatos de numeração) sem alterar o código que
usa os padrões.

Limitação conhecida: os padrões de exercício exigem que o marcador
esteja no início de uma linha. Um enunciado cuja primeira linha
comece coincidentemente com um número seguido de ``.``/``)``/``-``
pode ser interpretado como um novo exercício. Isso é aceitável para a
primeira versão e fica registrado aqui como ponto de atenção — o
parser não tenta adivinhar quais marcadores são falsos positivos, mas
sinaliza os sinais objetivos que costumam acompanhá-los (numeração
que regride ou se repete).
~~~~

*comentário, linha 32*

~~~~text
Um marcador de exercício termina em espaço/tab (``"1. Qual..."``) ou no
fim da linha (``"1."`` sozinho, com o enunciado começando na linha
seguinte). Sem a segunda alternativa, um documento inteiro nesse
formato não produziria nenhum exercício — o conteúdo desapareceria em
silêncio, que é justamente o que este projeto evita.
~~~~

*comentário, linha 41*

~~~~text
"1) " (com texto na mesma linha: um "3)" sozinho numa linha é o fim de uma fração ou de uma expressão, não um exercício)
~~~~

*comentário no fim da linha, linha 51*

~~~~text
"Exercício 1" — mesmo molde de "Questão N"; confirmado contra um
~~~~

*comentário, linha 52*

~~~~text
PDF real de validação (apostila que numera por "Exercício N.", nunca
"Questão N" nem "N.") na Fase 1 de leitura de PDF.
~~~~

*comentário, linha 56*

~~~~text
Rótulos de A a F: o intervalo das provas cobertas (as de múltipla escolha vão de A a E, e as listas de itens
de geometria, de a) a f)). Uma alternativa "G)" não é reconhecida como marcador e permanece no texto da
alternativa anterior (ver README).
~~~~

*comentário, linha 64*

~~~~text
Marcadores "fracos": "Q1." e "(1)". Um "(1)" no começo de uma linha também é o número de uma equação, e um "Q1" pode ser um símbolo,
então eles só valem como marcador de exercício quando formam uma **sequência** (1, 2, 3...) e o documento não tem marcadores comuns
em maior número (ver ``parsing/exercise_segmenter.py``). Por isso ficam fora de ``EXERCISE_PATTERNS``, que não tem essa proteção.
~~~~

*comentário no fim da linha, linha 69*

~~~~text
"(1) texto"; o "(1)" sozinho na linha é número de equação
~~~~

*comentário, linha 73*

~~~~text
As palavras de um título de seção de enunciados ou de soluções, sem acento e em minúscula (ver ``parsing/docx_parser.py``, que decide o
tipo, e ``extraction/pdf.py``, que separa a primeira linha em negrito de um bloco quando ela é um título assim).
~~~~

## `domain/document.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Estrutura física de um documento extraído, antes de qualquer parsing.

Um TXT converge para uma única string (``RawDocument``, em ``models``).
Um DOCX não: ele é uma sequência de parágrafos, e cada parágrafo é uma
sequência de *runs* — trechos contíguos com a mesma formatação. Achatar
isso para uma string na hora da extração perderia negrito e itálico
antes que qualquer camada pudesse aproveitá-los.

Estes tipos descrevem apenas o que estava no arquivo: parágrafos, runs e
formatação. Nada aqui sabe o que é enunciado, alternativa ou exercício —
essa interpretação é da camada ``parsing``.

Não confundir com ``Block``/``TextBlock`` de ``models``: aqueles são o
conteúdo já interpretado, dentro de um ``Statement`` ou ``Alternative``.
Os tipos daqui são a matéria-prima que antecede essa interpretação.
~~~~

*comentário, linha 143*

~~~~text
De onde um parágrafo de DOCX veio, quando não é um parágrafo comum do corpo (``RawParagraph.notes``): o parser
registra cada um em ``issues`` dos exercícios que o contêm.
~~~~

*comentário no fim da linha, linha 145*

~~~~text
o parágrafo é de uma célula de tabela: o texto foi linearizado
~~~~

*comentário no fim da linha, linha 146*

~~~~text
o parágrafo é de uma caixa de texto, posto logo depois do parágrafo âncora
~~~~

*comentário no fim da linha, linha 147*

~~~~text
o parágrafo tinha texto excluído por alteração rastreada (não extraído)
~~~~

*comentário no fim da linha, linha 148*

~~~~text
o rótulo do começo do parágrafo é a numeração automática do Word, reconstruída
~~~~

### `RawRun`

*docstring, linha 27*

~~~~text
Trecho contíguo de texto com uma mesma formatação.

``text`` é o texto exatamente como está no arquivo, sem nenhuma
correção ou normalização.

``vertical_align_inferred`` diz que ``vertical_align`` **não** veio de
um ``w:vertAlign`` do arquivo: foi deduzido pelo extrator de um trecho
curto deslocado (``w:position``) — ver ``extraction/docx.py``. Não vai
para o bloco de texto: serve só para o parser registrar a dedução em
``issues`` do exercício, porque é ele quem sabe a que exercício o trecho
pertence.

``is_math_font`` diz que o trecho é de fórmula — veio de uma fonte de
matemática ou tem caracteres do alfabeto matemático do Unicode (ver
``extraction/pdf.py``) —: texto nativo de PDF que *parece* texto comum,
mas pode estar incorreto ou fora de ordem (uma fórmula). Mesma ideia de
``vertical_align_inferred``: não vai para o bloco de texto, serve para o
parser sinalizar em ``issues`` **e** rebaixar a confiança do exercício —
diferente de ``vertical_align_inferred``, que só sinaliza.

``unmapped_offsets`` são as posições, em ``text``, dos caracteres que a
leitura de PDF trocou por U+FFFD: o arquivo tinha ali um código que a
fonte não mapeia para Unicode e que sairia como caractere de controle,
proibido no XML do Word (ver ``domain/xml_text.py``). É a exceção ao
"exatamente como está no arquivo", e por isso fica registrada: o parser
conta as trocas de cada exercício em ``issues`` e rebaixa a confiança.
~~~~

*comentário, linha 62*

~~~~text
Só PDF: ``vertical_align`` foi deduzido da geometria (trecho menor, com a linha de
base deslocada: ``extraction/pdf_scripts.py``). Diferente de
``vertical_align_inferred`` (a heurística do DOCX, que só sinaliza), o parser
sinaliza **e** rebaixa a confiança do exercício.
~~~~

*comentário, linha 67*

~~~~text
Só PDF: os caracteres que a leitura restaurou por tabela de fonte (a ligatura
"fi", as aspas, o travessão de uma fonte TeX sem ToUnicode: extraction/pdf.py),
em vez de deixar um U+FFFD. O parser os conta em issues e rebaixa a confiança.
~~~~

*comentário, linha 72*

~~~~text
Só PDF: o trecho faz parte de uma fórmula inline recortada (chave em
``RichRawDocument.regions``) — vira ``TextBlock.region``.
~~~~

*comentário, linha 75*

~~~~text
Só PDF: o trecho é uma linha só de número ("81.") que parecia o marcador de um
exercício, mas é parte de uma fração: o parser não abre exercício nele, e o
exercício em que ele está recebe um aviso.
~~~~

*comentário, linha 79*

~~~~text
Só PDF: o trecho está dentro de um desenho vetorial que não virou figura (uma moldura, uma
tabela de células): o texto fica no texto, mas pode ser rótulo de uma figura não reconhecida, e
o exercício em que ele está recebe um aviso.
~~~~

*comentário, linha 83*

~~~~text
Só PDF: o texto foi ACRESCENTADO pela reconstrução de uma fração (a barra "/" e os parênteses de uma peça de mais de
um termo), e não estava no PDF: o verificador de zero perda o conta como transformação esperada.
~~~~

*comentário, linha 86*

~~~~text
Só PDF: o trecho é uma linha curta (um dígito, uma letra, um sinal) logo abaixo da linha de cima e sob o texto dela,
num bloco à parte (``extraction/pdf_orphans.py``): quase sempre é parte de uma fração, de um expoente ou de um
índice que a leitura não juntou. Virou um parágrafo próprio, e o exercício em que ele está recebe um aviso. Só o
primeiro trecho da linha leva a marca.
~~~~

### `MathRun`

*docstring, linha 95*

~~~~text
Uma equação (Office MathML) no fluxo de um parágrafo.

Irmã de ``RawRun``, mas não é texto: ``xml`` é o XML completo do nó
``m:oMath`` (equação em linha) ou ``m:oMathPara`` (equação em destaque,
``is_display=True``), exatamente como está no documento, para que possa
ser reinjetada tal e qual. Nada aqui interpreta a matemática.

Não há atributo ``text`` de propósito: código que junte ``run.text`` de
um parágrafo deve falhar em vez de descartar a equação em silêncio.
~~~~

### `ImageRun`

*docstring, linha 112*

~~~~text
Uma imagem (``w:drawing``) no fluxo de um parágrafo.

Irmã de ``RawRun``, mas não é texto. Guarda a **posição** da imagem e
como ela é exibida ali; os bytes ficam em ``RichRawDocument.images``,
uma vez por arquivo, porque a mesma figura costuma ser referenciada de
vários pontos do texto.

Como ``MathRun``, não tem atributo ``text`` de propósito: código que
junte o texto de um parágrafo deve falhar em vez de descartar a imagem
em silêncio.

Os campos são opcionais porque nem todo ``w:drawing`` é uma imagem
embutida (um gráfico ou uma imagem vinculada não têm parte no pacote):
nesse caso resta a posição, que é o essencial.
~~~~

*comentário, linha 132*

~~~~text
Uma imagem de PDF que não pôde ser convertida para um formato que o
Word aceita (ver ``extraction/pdf.py``): fica só a posição, sem bytes,
e o parser registra o motivo em ``issues`` do exercício.
~~~~

*comentário, linha 136*

~~~~text
Só PDF: a imagem é o recorte de uma região (``RichRawDocument.regions``).
~~~~

*comentário, linha 138*

~~~~text
Só PDF: a região foi planejada para um lugar que a leitura não chegou a emitir (a linha dela foi retirada,
por exemplo) e saiu no fim da página, para não sumir: o parser avisa no exercício que a contém.
~~~~

### `RawParagraph`

*docstring, linha 153*

~~~~text
Um parágrafo do documento de origem, como lista de runs.

Os itens são ``RawRun`` (texto com formatação), ``MathRun`` (equação)
ou ``ImageRun`` (imagem), na ordem em que aparecem no parágrafo. Um
parágrafo vazio é representado com ``runs`` vazia, e não descartado:
ele faz parte da estrutura do documento.
~~~~

*comentário, linha 162*

~~~~text
Só DOCX: ``NOTE_TABLE``, ``NOTE_TEXTBOX``, ``NOTE_DELETED`` e ``NOTE_AUTO_NUMBER`` (ver acima).
~~~~

*comentário, linha 164*

~~~~text
Só PDF. ``page`` (de 1) é a página do parágrafo. ``is_title`` diz que ele
é um título de seção — uma linha curta, isolada e em destaque (negrito, e
fonte maior que a do corpo ou sem os dois-pontos de um rótulo) —, que o
parser usa para separar "Exercícios – Soluções" dos enunciados.
~~~~

*comentário, linha 170*

~~~~text
O título tem a fonte maior que a do corpo (a caixa de título do LaTeX): só um
título assim, ou um com palavra de seção, é cortado do exercício em que está.
~~~~

### `RichRawDocument`

*docstring, linha 177*

~~~~text
Saída da extração de um formato que carrega formatação (DOCX).

Equivalente ao ``RawDocument`` do TXT, mas preservando a estrutura
física em vez de uma única string. Não deriva de ``RawDocument``
justamente para não carregar um campo ``text`` achatado, que
duplicaria o conteúdo e poderia divergir dos parágrafos.
~~~~

*comentário, linha 187*

~~~~text
As imagens físicas, uma entrada por arquivo dentro do pacote. O tipo
vem de ``models`` porque é o mesmo dado que segue para a representação
intermediária: copiá-lo em dois tipos iguais não traria nada.
~~~~

*comentário, linha 191*

~~~~text
Elementos repetidos de página retirados do texto (cabeçalho, rodapé,
número de página, imagem decorativa) — ver ``extraction/pdf.py``.
~~~~

*comentário, linha 194*

~~~~text
Regiões recortadas (fórmulas, figuras) — ver ``models.Region``.
~~~~

## `domain/models.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Modelo de dados central do Exercise Formatter.

Define a representação intermediária dos exercícios: independente do
formato de entrada (TXT nesta versão; DOCX/PDF/OCR futuramente) e do
formato de saída (LaTeX/PDF/templates futuramente).
~~~~

*comentário, linha 220*

~~~~text
O expoente ou o índice de uma peça de fração, em Unicode ("kx²", "D₁"): o que o PDF tinha como um trecho menor e
mais alto (ou mais baixo). O Word o escreve como ``m:sSup``/``m:sSub`` e o modo "só texto" o mostra assim.
~~~~

*comentário, linha 331*

~~~~text
O estilo de parágrafo que a saída em Word usa para o título de seção. O leitor de DOCX só trata como título (e, então, como seção
ou gabarito) o parágrafo com este estilo: assim reler o Word que o programa gera reproduz as seções, e um DOCX de outra origem
(com estilos de título de uso próprio) não muda.
~~~~

### `ExerciseType`

*docstring, linha 17*

~~~~text
Classificação estrutural do exercício identificado.
~~~~

### `Confidence`

*docstring, linha 25*

~~~~text
Nível de confiança do parser sobre a estrutura identificada.

O sistema não corrige silenciosamente estruturas ambíguas: quando a
identificação não é clara, o exercício é marcado com confiança
reduzida e os motivos ficam registrados em ``Exercise.issues``.
~~~~

### `VerticalAlign`

*docstring, linha 38*

~~~~text
Posição vertical de um trecho de texto: na linha, sobrescrito ou
subscrito (o ``w:vertAlign`` do Word).

É um campo só, e não dois booleanos, porque os três estados se excluem:
um caractere é sobrescrito **ou** subscrito, nunca os dois. Dois
booleanos soltos permitiriam representar um estado que não existe.
Os valores são os do próprio Word.
~~~~

### `SourcePosition`

*docstring, linha 54*

~~~~text
Posição de um trecho no texto de origem, para auditoria/rastreabilidade.

Offsets de caractere são a unidade "portável": qualquer extrator
futuro (DOCX, PDF, OCR) converge para texto puro, então offsets
continuam fazendo sentido. Números de linha são mantidos como
conveniência para revisão manual de arquivos TXT.
~~~~

### `make_position`

*docstring, linha 69*

~~~~text
Constrói um SourcePosition calculando os números de linha (1-indexados).
~~~~

### `RawDocument`

*docstring, linha 78*

~~~~text
Saída da etapa de extração: texto puro do documento de origem.
~~~~

### `Block`

*docstring, linha 86*

~~~~text
Base de um trecho de conteúdo dentro de um enunciado, alternativa
ou preâmbulo.

O conteúdo estruturado deixa de ser uma ``str`` única e passa a ser
uma lista de blocos, para que formatos com formatação (DOCX) possam
preservá-la sem mudar o modelo. Há dois tipos: ``TextBlock`` (texto) e
``EquationBlock`` (equação). Eles não compartilham comportamento, então
a base continua sendo uma classe comum, sem contrato: quem consome
trata cada tipo explicitamente (o exportador JSON levanta ``TypeError``
diante de um tipo que não conhece, em vez de omiti-lo).

Um TXT só produz ``TextBlock``: equações existem apenas em formatos
que as carregam (DOCX).
~~~~

### `TextBlock`

*docstring, linha 104*

~~~~text
Trecho de texto puro, com marcação opcional de formatação.

``text`` é sempre o texto original, sem nenhuma correção. Um TXT não
carrega formatação, então o parser TXT nunca ativa ``is_bold``,
``is_italic`` nem ``is_strikethrough``.

``is_strikethrough`` é o riscado simples do Word (``w:strike``); o
riscado duplo (``w:dstrike``) não é lido — ver as limitações conhecidas.
``vertical_align`` é o sobrescrito/subscrito (``w:vertAlign``) de
fórmulas escritas como texto comum ("H₂O", "Ca²⁺"); um TXT sai sempre
na linha (``BASELINE``).
~~~~

*comentário, linha 122*

~~~~text
Só PDF: o trecho pertence a uma fórmula **inline** recortada (chave em
``ExerciseDocument.regions``). O texto fica; a saída pode trocá-lo pela
imagem da linha (opção "imagens").
~~~~

### `EquationBlock`

*docstring, linha 130*

~~~~text
Equação (Office MathML), preservada como XML e não como texto.

``xml`` é o nó ``m:oMath`` (em linha) ou ``m:oMathPara`` (em destaque,
``is_display=True``) exatamente como veio do documento de origem. O
sistema não interpreta nem converte a matemática: o bloco existe para
que um gerador de saída saiba que ali há uma equação a reinjetar, e
não texto.
~~~~

### `FrameKind`

*docstring, linha 149*

~~~~text
A moldura (uma caixa de resposta) em volta de uma fórmula recortada.
~~~~

*comentário no fim da linha, linha 152*

~~~~text
cerca mais que a fórmula: o recorte não a leva
~~~~

### `RegionMode`

*comentário no fim da linha, linha 157*

~~~~text
o texto fica; o recorte da linha é guardado à parte
~~~~

### `Region`

*docstring, linha 162*

~~~~text
Uma região recortada da página de um PDF: uma fórmula ou uma figura
    vetorial, como **imagem** da página original.

    A imagem (``image``, chave em ``ExerciseDocument.images``) é o que dá
    fidelidade: uma fração extraída como texto sai em pedaços, e um desenho
    vetorial não sai. Nada se perde por isso: ``text`` é o texto extraído da
    região (as linhas na ordem de leitura, separadas por ``"
"``), e
    ``alt_text`` é o mesmo texto numa linha só, para o texto alternativo da
    imagem no Word.

    ``page`` conta de 1; ``bbox`` é o retângulo recortado, em pontos, na
    página (origem no canto superior esquerdo, como o PyMuPDF).

    Ponto de extensão: ``latex`` fica ``None`` nesta versão. Uma camada
    futura de reconhecimento (recorte -> LaTeX -> equação do Word) preenche o
    campo sem mudar mais nada do modelo — ver o README, "Recortes de região".
    
~~~~

*comentário, linha 188*

~~~~text
Figura feita de linhas retas em grade, com texto dentro: talvez uma
tabela, recortada como figura (ver ``extraction/pdf.py``).
~~~~

*comentário, linha 191*

~~~~text
O tipo do exercício a que a região pertence, pela posição (``None`` se
ela está no preâmbulo): uma fórmula da lista de soluções é de solução.
~~~~

*comentário, linha 194*

~~~~text
Só uma fórmula **inline**: por que o texto dela não é confiável (``"U+FFFD"``,
``"estrutura empilhada"``, ``"peça de fonte matemática"``, ``"símbolo sem
mapeamento"``). Vazio: o texto "resolveu bem". Com motivo, o modo automático do
Word exibe a linha inteira como imagem (o texto continua aqui e no texto alternativo).
~~~~

*comentário, linha 199*

~~~~text
Só uma fórmula: há uma moldura (uma caixa de resposta) em volta dela. ``INCLUDED``: a
imagem a leva (e o texto a perde); ``NOT_SIMPLE``: a moldura cerca mais que a
fórmula, e o recorte não a leva. ``None``: sem moldura.
~~~~

*comentário, linha 203*

~~~~text
Só uma fração empilhada em fonte comum (numerador e denominador em linhas separadas do PDF,
``extraction/pdf_fractions.py``): ``(numerador, denominador)``. O texto das duas peças fica no
fluxo (zero perda); a saída do Word a escreve como fração nativa (OMML), ou como "a/b".
~~~~

*comentário, linha 207*

~~~~text
Só uma fração empilhada que está **dentro** de uma fórmula inline (a linha do "(Epel = kx²/2)." é uma fórmula
inline, e a fração é uma parte dela): o identificador da fórmula que a contém. Quando a fórmula sai como
imagem (a linha inteira), a imagem já cobre a fração e ela não é escrita de novo.
~~~~

*comentário, linha 211*

~~~~text
Só uma figura: ela estava **ao lado** do texto no PDF (as linhas se sobrepõem a ela na vertical, em faixas
horizontais disjuntas). Entrou depois do último parágrafo que tem uma linha ao lado dela, e o lugar é aproximado.
~~~~

*comentário, linha 214*

~~~~text
Só uma região **display**: o que a leitura restaurou por tabela de fonte no texto dela (a ligatura "fi",
as aspas, o travessão: ``extraction/pdf.py``). Quando o texto aparece no lugar da imagem, ele foi
reconstruído, não lido: o parser avisa no exercício. Uma fórmula inline fica no fluxo, que já conta.
~~~~

### `split_scripts`

*docstring, linha 243*

~~~~text
Uma peça de fração em pedaços ``(tipo, texto)``: ``""`` é texto comum, ``"sup"`` um expoente, ``"sub"`` um
índice. O expoente ou índice é o que o Unicode escreve (``kx²``, ``D₁``) ou o que está entre chaves depois de
``^`` ou ``_`` (``x_{A}``: o índice ``A``, que o Unicode não tem). O Word escreve cada um sobre a palavra que o
antecede (``m:sSup``, ``m:sSub``).
~~~~

### `fraction_text`

*docstring, linha 278*

~~~~text
A fração em "só texto": ``a/b``, com parênteses numa peça de mais de um termo (soma, diferença ou palavras
separadas: ``n+1``, ``xA + xB``), onde a barra, sozinha, mudaria o sentido. O expoente e o índice que o Unicode
não escreve (``^{n+1}``, ``_{AB}``) saem como ``^n+1`` e ``_AB``.
~~~~

### `needs_parentheses`

*docstring, linha 290*

~~~~text
A peça de uma fração tem mais de um termo (soma, diferença ou palavras separadas: ``n+1``, ``xA + xB``): na
divisão escrita em uma linha, ``a/b``, ela precisa de parênteses. Um sinal na frente (``−3``) não conta.
~~~~

### `split_superscript`

*docstring, linha 298*

~~~~text
``kx²`` -> (``kx``, ``2``): o expoente em Unicode no fim de uma peça de fração, de volta em caracteres
comuns. Sem expoente (ou só expoente), (texto, "").
~~~~

### `split_subscript`

*docstring, linha 305*

~~~~text
``D₁`` -> (``D``, ``1``): o índice em Unicode no fim de uma peça de fração. Sem índice, (texto, "").
~~~~

### `DocumentImage`

*docstring, linha 312*

~~~~text
Uma imagem **física** do documento, guardada uma única vez.

Um mesmo arquivo de imagem costuma ser referenciado de vários pontos do
texto (numa prova real, a mesma figura aparecia em três alternativas do
mesmo exercício, por três relacionamentos diferentes). O arquivo existe
uma vez só dentro do ``.docx``, e aqui também: as imagens ficam em
``ExerciseDocument.images``, e cada ``ImageBlock`` aponta para a chave.
Assim os bytes não se repetem, e "a mesma figura aparece três vezes"
continua sendo uma informação legível do documento.

``content_type`` vem do ``[Content_Types].xml`` do pacote — não é
adivinhado pela extensão do nome do arquivo.
~~~~

*comentário no fim da linha, linha 326*

~~~~text
"word/media/image4.png"; é também a chave na coleção
~~~~

### `DiscardedKind`

*comentário no fim da linha, linha 341*

~~~~text
só PDF: a arte do tamanho da página, atrás do texto (``pdf_decor``)
~~~~

*comentário no fim da linha, linha 342*

~~~~text
só PDF: a moldura (borda e sombra) de um cartão com a questão dentro (``pdf_decor``)
~~~~

*comentário no fim da linha, linha 343*

~~~~text
só PDF: texto desenhado duas vezes no mesmo lugar; a cópia sai (``pdf_duplicates``)
~~~~

*comentário no fim da linha, linha 344*

~~~~text
só DOCX: uma parte do arquivo que não é lida (cabeçalho, rodapé, notas), com texto
~~~~

### `DiscardedElement`

*docstring, linha 349*

~~~~text
Um elemento repetido de página (cabeçalho, rodapé, número de página,
imagem decorativa) retirado do texto do documento antes do parsing.

Nada some em silêncio: cada retirada fica aqui. Uma entrada por forma
normalizada do texto (ou por imagem), com a página — 1, 2, ... — de cada
ocorrência retirada, na ordem do documento; a contagem é
``len(pages)``. ``normalized`` é a linha com cada número trocado por
"#" — "1 / 52" ... "52 / 52" são uma entrada só, "# / #" —, e
``example`` é o texto exato da primeira ocorrência. O texto exato de
cada ocorrência continua no PDF, na página registrada. ``image`` é a
chave da imagem em ``ExerciseDocument.images``, onde os bytes continuam
guardados.
~~~~

### `ImageBlock`

*docstring, linha 372*

~~~~text
Uma imagem do documento de origem, na posição em que estava.

Os bytes não ficam aqui: ``image`` é a chave da imagem física em
``ExerciseDocument.images``. O que é próprio **desta ocorrência** são as
dimensões de **exibição** (``width_emu``/``height_emu``, do ``wp:extent``
do ``w:drawing``), que não se confundem com o tamanho nativo do arquivo
— a mesma figura pode aparecer em tamanhos diferentes. A unidade é a
nativa do OOXML, EMU (914400 por polegada), sem conversão.

Os campos são opcionais porque nem todo ``w:drawing`` é uma imagem
embutida: um gráfico, uma forma ou uma imagem vinculada (``r:link``) não
têm parte de imagem no pacote. Nesse caso o bloco continua marcando a
posição, sem conteúdo — o que importa é não perder o lugar em silêncio.

O exercício que contém uma imagem é sinalizado em ``issues``.
~~~~

*comentário, linha 393*

~~~~text
Só PDF: a imagem é o recorte de uma região (fórmula em destaque ou figura
vetorial) — chave em ``ExerciseDocument.regions``, que guarda o texto
extraído dela.
~~~~

### `Preamble`

*docstring, linha 401*

~~~~text
Texto que antecede o primeiro exercício identificado.

Cabeçalhos de prova, dados da instituição e instruções gerais não
pertencem a nenhum exercício. Sem este campo esse trecho seria
simplesmente descartado pelo segmentador — o documento perderia
conteúdo em silêncio. Como qualquer entidade estruturada, carrega
``position`` para rastreabilidade; os blocos guardam o trecho sem
espaços nas bordas, e a posição delimita o trecho original completo.
~~~~

*comentário, linha 413*

~~~~text
Os avisos do preâmbulo, no mesmo sentido dos de ``Exercise.issues`` (um
preâmbulo não tem confiança): o que a leitura de PDF trocou ou pode ter
errado nele — trechos em fonte de matemática, fórmulas e figuras recortadas,
caracteres não mapeados. Uma contagem por tipo, e não uma mensagem por trecho.
~~~~

### `Alternative`

*docstring, linha 430*

~~~~text
Uma alternativa de um exercício de múltipla escolha.
~~~~

### `ExerciseKind`

*docstring, linha 438*

~~~~text
De que parte do documento o exercício é: um enunciado (o padrão), a
resolução de um enunciado (``SOLUTION``: o roteiro que traz a lista de
enunciados e, depois, a lista de soluções, com a numeração recomeçando) ou
``UNDEFINED`` quando há indício de outra lista (a numeração recomeça numa
página nova) mas nenhum título que diga qual. Nada é descartado por causa
disto: a exportação em JSON traz todos, e quem exclui é a seleção da
interface (e ``--solutions`` na CLI).
~~~~

### `Exercise`

*docstring, linha 453*

~~~~text
Um exercício identificado e estruturado a partir do documento de origem.
~~~~

*comentário, linha 463*

~~~~text
Só PDF: ver ``ExerciseKind``. Um TXT e um DOCX são sempre enunciados.
~~~~

### `Section`

*docstring, linha 469*

~~~~text
Um título de seção — "Exercícios – Soluções", "Gabarito", o título de uma
caixa de um roteiro — e o texto de abertura que vem depois dele, até o
próximo exercício. Só PDF.

O título e o que vem depois dele não pertencem ao exercício anterior: antes,
ficavam no fim do texto dele ("Exercício 12 ... PIC 2026 – Exercícios –
Soluções"). Agora o exercício termina onde o título começa. Nada se perde: o
título e o texto de abertura estão aqui, e vão para o JSON.

``kind`` é o tipo de exercício que o título abre (``ExerciseKind``), ou
``None`` se ele não diz (um título de capítulo); ``page`` conta de 1;
``position`` vai do começo do título ao fim do texto de abertura, e
``issues`` registra o que a leitura pode ter errado nesse texto, como em
``Preamble.issues``.
~~~~

### `ArbiterChange`

*docstring, linha 495*

~~~~text
Uma troca de rótulo que o árbitro fez (``pipeline/arbitro.py``) e a leitura aplicou: o trecho (só para o professor conferir; o texto não
passa pelo árbitro de volta), o rótulo de antes e o de depois, e a confiança que o modelo disse ter.
~~~~

### `ArbiterSummary`

*docstring, linha 507*

~~~~text
O que o árbitro fez num documento: quantos blocos de confiança média ou baixa foram consultados e as trocas aplicadas.
~~~~

*comentário no fim da linha, linha 511*

~~~~text
blocos de confiança média ou baixa que passaram do teto de consultas e não foram perguntados
~~~~

*comentário no fim da linha, linha 512*

~~~~text
consultas que falharam (o bloco ficou como o parser leu)
~~~~

### `ExerciseDocument`

*docstring, linha 517*

~~~~text
Representação intermediária completa de um documento processado.
~~~~

*comentário, linha 523*

~~~~text
As imagens físicas do documento, uma entrada por arquivo, chaveadas
pelo nome da parte. Um TXT nunca tem imagens: fica vazio.
~~~~

*comentário, linha 526*

~~~~text
Elementos repetidos de página retirados do texto (só PDF tem página;
TXT e DOCX deixam vazio).
~~~~

*comentário, linha 529*

~~~~text
Regiões recortadas de um PDF (fórmulas e figuras), por identificador —
ver ``Region``. TXT e DOCX deixam vazio.
~~~~

*comentário, linha 532*

~~~~text
Os títulos de seção que a leitura tirou do texto dos exercícios (e do fim do
preâmbulo), na ordem do documento — ver ``Section``. TXT e DOCX: vazio.
~~~~

*comentário, linha 535*

~~~~text
Só quando um árbitro foi usado (``pipeline/arbitro.py``); ``None`` é a leitura de sempre.
~~~~

## `domain/xml_text.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Caracteres que o XML 1.0 não admite, e a troca deles por U+FFFD.

O ``.docx`` é XML 1.0, que só admite tab, LF, CR e os caracteres a partir de
U+0020, menos os substitutos (U+D800–U+DFFF) e U+FFFE/U+FFFF. Um caractere
fora disso faz o ``lxml`` recusar o texto e derruba a exportação para o
Word. Chegam assim, por exemplo, os marcadores de lista e os símbolos de
fórmula de um PDF cuja fonte não tem mapa ``ToUnicode`` (ver
``extraction/pdf.py``), e um ``\f`` ou ``\v`` de um TXT.

U+007F–U+009F **não** entram: o XML 1.0 os admite, e o Word abre sem pedir
reparo um ``.docx`` que os tenha (conferido no Word de verdade).

Fica no domínio porque serve às duas pontas: a leitura de PDF troca e
registra (o parser avisa no exercício), e o gerador de Word troca como rede
de segurança, para o que chegar de qualquer origem.
~~~~

### `replace_xml_invalid`

*docstring, linha 28*

~~~~text
``text`` com cada caractere inválido em XML 1.0 trocado por U+FFFD, e
as posições trocadas. A troca é de um caractere por um: as posições e o
comprimento do texto não mudam.
~~~~

## `extraction/docx.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Extração de conteúdo de arquivos DOCX, preservando a formatação.

Esta camada só lê o arquivo físico: devolve os parágrafos e os runs com
suas marcações de negrito, itálico, tachado e sobrescrito/subscrito. Não identifica exercícios, enunciados
ou alternativas — isso é responsabilidade da camada ``parsing``
(``parsing/docx_parser.py``), que só se encontra com este extrator no
``pipeline``: nenhum dos dois conhece o outro.

O ``txt_extractor`` continua sendo uma função simples, porque um TXT não
tem estrutura a percorrer. Aqui há uma classe (``DocxExtractor``) por
pedido explícito de quem conduz o projeto; as duas formas ainda não
foram reconciliadas com o contrato documentado no README
(``extract_<formato>(path)``).

``python-docx`` é uma dependência opcional (extra ``docx``).

O corpo é percorrido **na ordem do documento** (os filhos de ``w:body``):
parágrafos, tabelas (linhas e células em ordem de leitura, também as
aninhadas; cada parágrafo de célula vira um parágrafo extraído, marcado com
``NOTE_TABLE``) e controles de conteúdo de bloco (``w:sdt``).

Dentro do parágrafo, o texto de hiperlinks, revisões rastreadas inseridas
(``w:ins``, ``w:moveTo``), controles de conteúdo, marcas inteligentes e
campos simples é extraído, na ordem do documento, com a formatação de cada
run. O destino (URL) do link não faz parte do modelo intermediário: só o texto
visível é preservado. O texto excluído por alteração rastreada (``w:del``,
``w:moveFrom``) **não** entra, e o parágrafo fica marcado (``NOTE_DELETED``).

O texto de uma caixa de texto (``w:txbxContent``) entra como parágrafos logo
depois do parágrafo âncora (``NOTE_TEXTBOX``). Dentro de
``mc:AlternateContent`` só o ``mc:Choice`` é lido (o ``mc:Fallback`` repete o
conteúdo em outro formato), e o ``mc:Fallback`` só se não há ``mc:Choice``.

Equações (Office MathML, ``m:oMath`` e ``m:oMathPara``) são preservadas
como ``MathRun``, com o XML completo do nó, na posição em que aparecem
entre os runs. O extrator não interpreta a matemática.

Imagens (``w:drawing``) viram ``ImageRun``, na posição em que estão.

Não são lidos, e ficam registrados em ``RichRawDocument.discarded``
(``DiscardedKind.DOCX_PART``): o texto de cabeçalhos, rodapés, notas de
rodapé e notas de fim do DOCX de entrada.

Limitação conhecida: em DOCX, ``run.bold``/``run.italic`` valem ``True``,
``False`` ou ``None``. ``None`` significa "herda do estilo" — um texto em
negrito por causa do estilo do parágrafo (um título, por exemplo) chega
aqui como ``None``, e é registrado como ``is_bold=False``. Esta versão lê
apenas a formatação aplicada diretamente ao run, sem resolver a herança
de estilos. O mesmo vale para o tachado (``run.font.strike``) e para o
sobrescrito/subscrito (``run.font.superscript``/``subscript``).

Limitação conhecida: só o tachado **simples** (``w:strike``) é lido. O
tachado **duplo** (``w:dstrike``) é outro elemento e chega aqui como texto
sem tachado.

Sobrescrito e subscrito vêm do ``w:vertAlign`` do run. Há documentos que
não o usam: a lista real da FUVEST grava o "2" de "H2O" e o "2+" de "Ca2+"
como texto **deslocado** (``w:position``) e **diminuído** (``w:sz``), sem
``w:vertAlign`` nenhum. Para esses, a posição vertical é **inferida** —
ver ``_infer_vertical_align`` — e marcada como inferida no ``RawRun``, para
que o parser a registre em ``issues``.
~~~~

*comentário, linha 86*

~~~~text
python-docx é uma dependência opcional (extra "docx"): o núcleo, que só
processa TXT, não pode exigi-la. Por isso o import falho não derruba o
módulo — quem precisa do DOCX recebe um erro claro ao instanciar o
extrator, e o pipeline TXT continua funcionando sem a biblioteca.
~~~~

*comentário, linha 104*

~~~~text
O que o python-docx levanta diante de um arquivo que não é um DOCX
válido: inexistente, vazio, texto renomeado ou truncado
(``PackageNotFoundError``), zip sem as partes do documento
(``KeyError``, ``BadZipFile``), XML malformado (``XMLSyntaxError``)
e XML cuja raiz não é um documento (``AttributeError``).
~~~~

*comentário, linha 119*

~~~~text
Nomes de tag no formato ``{namespace}nome``, comparados por igualdade
exata: são o namespace ``w`` (WordprocessingML) e o ``m`` (Office MathML),
e não qualquer tag que "termine em" oMath.
~~~~

*comentário, linha 133*

~~~~text
Os contêineres de bloco que se percorrem para achar parágrafos (tabelas, linhas, células, controles de
conteúdo), e os de dentro do parágrafo cujo texto entra na ordem em que está.
~~~~

*comentário, linha 141*

~~~~text
O texto excluído por alteração rastreada: não entra no texto extraído.
~~~~

*comentário, linha 143*

~~~~text
As partes do pacote cujo texto não é lido.
~~~~

*comentário, linha 149*

~~~~text
Dentro de um ``w:drawing``: ``a:blip`` aponta (por ``r:embed``) para a parte
de imagem do pacote, e ``wp:extent`` diz o tamanho de **exibição**.
~~~~

*comentário, linha 155*

~~~~text
Os filhos de um ``w:r`` que viram texto, exatamente os mesmos que o
``python-docx`` usa em ``run.text`` (e com a mesma conversão, ``str(e)``):
assim percorrer o run à mão não muda uma vírgula do texto extraído.
~~~~

*comentário, linha 520*

~~~~text
--- sobrescrito/subscrito inferido de texto deslocado ----------------------
~~~~

*comentário, linha 522*

~~~~text
Um documento pode escrever "H₂O" sem ``w:vertAlign``: o "2" é um trecho
**deslocado** (``w:position``, em meios-pontos; positivo sobe) e
**diminuído** (``w:sz``). Foi assim na lista real da FUVEST. Deslocamento
sozinho não basta — o mesmo documento desloca créditos de fonte inteiros
("Boletim Escolar Imaginário, 2001-02") em -1 e -2, com a fonte menor —,
então a regra exige, sempre, um trecho **curto** e deslocado, e mais uma de
duas coisas:
~~~~

*comentário, linha 530*

~~~~text
- fonte **visivelmente menor** que o texto em volta (o "2" de H2O: 8 pt no
meio de 14 pt, deslocado -1); ou
- deslocamento **grande**, mesmo sem fonte menor (o "−" de OH⁻: 14 pt,
deslocado +9).
~~~~

*comentário, linha 535*

~~~~text
Medido nas quatro listas reais disponíveis: nenhum crédito de fonte passa de
2 meios-pontos de deslocamento, e o "−" das cargas é sempre +9. O limite de
6 fica entre os dois, com folga para cada lado.
~~~~

*comentário, linha 539*

~~~~text
"Texto em volta" é o trecho **não deslocado** mais próximo no parágrafo, e
não o vizinho imediato. Num crédito de fonte todos os trechos estão
deslocados, e um pedaço curto dele ("In: ", 8 pt), ao lado do título do
livro (12 pt, também deslocado), viraria subscrito se o vizinho servisse de
referência. Sem texto não deslocado no parágrafo não há "em volta", e a
condição de tamanho não se aplica.
~~~~

*comentário, linha 546*

~~~~text
O pior erro possível é cosmético (um trecho sai elevado ou rebaixado), mas é
uma dedução: todo trecho inferido é marcado, e o parser o registra em
``issues``. Um ``w:vertAlign`` explícito sempre prevalece.
~~~~

*comentário no fim da linha, linha 552*

~~~~text
"visivelmente menor": no máximo 80% do texto em volta
~~~~

### `DocxReadError`

*docstring, linha 164*

~~~~text
O arquivo não pôde ser lido como um DOCX válido.

Erro do projeto (não do ``python-docx``) para que quem usa o extrator —
a CLI, por exemplo — o trate sem conhecer as exceções da biblioteca.
A exceção original fica em ``__cause__``.
~~~~

### `DocxExtractor`

*docstring, linha 183*

~~~~text
Lê um arquivo DOCX e devolve sua estrutura física.

Levanta ``ImportError`` (com instrução de instalação) ao ser criado se
o ``python-docx`` não estiver instalado.

``top_level_only`` lê só os parágrafos de nível superior do corpo (os
``w:p`` filhos de ``w:body``), sem tabelas, controles de bloco nem caixas de
texto: é o que o modelo de prova usa, que casa os parágrafos extraídos com
os blocos do corpo um a um. O texto dentro de cada parágrafo é lido por inteiro.
~~~~

### `DocxExtractor.extract`

*docstring, linha 200*

~~~~text
Percorre parágrafos e runs, montando o ``RichRawDocument``.

Parágrafos vazios são mantidos (com ``runs`` vazia) para não
descartar a estrutura do documento em silêncio.
~~~~

*comentário, linha 206*

~~~~text
Só a leitura do python-docx entra no try: bugs do nosso próprio
processamento não devem ser confundidos com "arquivo inválido".
~~~~

*comentário no fim da linha, linha 209*

~~~~text
antes de abrir: uma "bomba" de ZIP é recusada sem descompactar nada
~~~~

*comentário, linha 221*

~~~~text
As imagens físicas vão sendo recolhidas enquanto os parágrafos são
percorridos; cada arquivo entra uma vez só, mesmo referenciado de
vários pontos.
~~~~

*comentário, linha 226*

~~~~text
o modelo de prova (``top_level_only``) casa os parágrafos com os blocos do corpo um a um e não precisa do número
~~~~

### `DocxExtractor._walk_blocks`

*docstring, linha 237*

~~~~text
Os parágrafos de um contêiner de bloco (o corpo, uma célula, uma caixa de texto), na ordem do
documento: um parágrafo, e o que há dentro de tabelas (linhas e células, também aninhadas) e de
controles de conteúdo.
~~~~

*comentário no fim da linha, linha 242*

~~~~text
comentários e instruções de processamento têm tag não-str
~~~~

### `DocxExtractor._extract_paragraph`

*docstring, linha 249*

~~~~text
O parágrafo e, logo depois dele, os parágrafos das caixas de texto que ele ancora.
~~~~

*comentário, linha 255*

~~~~text
A posição vertical inferida precisa do parágrafo inteiro: o tamanho
de um trecho só é "menor" comparado ao texto em volta dele.
~~~~

*comentário no fim da linha, linha 260*

~~~~text
o título de seção que a nossa saída em Word escreve
~~~~

### `DocxExtractor._write_auto_number`

*docstring, linha 271*

~~~~text
Põe no começo do parágrafo o número da numeração automática do Word (que não está no texto do arquivo),
como se tivesse sido digitado, e marca o parágrafo. Só um parágrafo com texto leva o número (o contador avança
de qualquer jeito, como no Word); se o texto já começa pelo mesmo rótulo, nada é escrito.
~~~~

### `DocxExtractor._iter_content`

*docstring, linha 287*

~~~~text
Percorre os filhos de um parágrafo (ou hiperlink) em ordem de
documento, devolvendo runs de texto e equações — cada um junto com o
``w:r`` de onde veio (``None`` para o que não é texto), de onde a
inferência de sobrescrito/subscrito lê deslocamento e tamanho.

``paragraph.runs`` só traz os ``w:r`` diretos e deixaria de fora o
texto dos hiperlinks; ``iter_inner_content()`` traz os hiperlinks
mas não as equações, que não são runs. Por isso o percurso é feito
aqui, sobre o XML, para que texto, links e equações mantenham a
ordem em que aparecem.
~~~~

*comentário no fim da linha, linha 300*

~~~~text
comentários e instruções de processamento têm tag não-str
~~~~

### `DocxExtractor._extract_math`

*comentário, linha 313*

~~~~text
O nó vive dentro de um documento que declara dezenas de
namespaces na raiz; serializá-lo direto herdaria todas as
declarações (17, ~1,4 KB por equação). A cópia destacada carrega
só os namespaces que a equação de fato usa (``m:``, e ``w:`` nas
propriedades de fonte): o conteúdo é o mesmo, e o fragmento
continua completo e pode ser reinjetado sozinho.
~~~~

### `DocxExtractor._iter_run`

*docstring, linha 326*

~~~~text
Conteúdo de um ``w:r``: o texto e as imagens que ele contém.

Uma imagem é um ``w:drawing`` **dentro** do run (às vezes dentro de um
``mc:AlternateContent``), e ``run.text`` do python-docx não a enxerga:
sem este tratamento ela desapareceria sem deixar rastro. Um mesmo run
pode misturar texto e imagem, então os filhos são percorridos **uma vez
só, em ordem**, sem duplicar nem perder nenhuma imagem.
~~~~

*comentário, linha 339*

~~~~text
Caminho comum (nenhuma imagem): o texto vem do python-docx.
~~~~

### `DocxExtractor._extract_image`

*docstring, linha 380*

~~~~text
Resolve um ``w:drawing`` até a imagem do pacote.

A resolução do relacionamento (``r:embed`` -> parte) é a do próprio
``python-docx`` (``part.related_parts``), em vez de uma releitura do
``.rels`` à mão: é o mesmo pacote já aberto, e o ``content_type`` que
ele devolve vem do ``[Content_Types].xml``, não da extensão do nome.

Um ``w:drawing`` que não seja uma imagem embutida (gráfico, forma,
imagem vinculada) não tem parte: sobra a posição, sem conteúdo.
~~~~

*comentário, linha 403*

~~~~text
Relacionamento quebrado ou alvo que não é uma imagem: a posição
é preservada mesmo assim.
~~~~

### `DocxExtractor._display_size`

*docstring, linha 420*

~~~~text
Tamanho de **exibição** do ``wp:extent``, em EMU.

Não é o tamanho nativo do arquivo de imagem: é como a imagem aparece
no documento, que é o que importa para remontar a prova.
~~~~

### `DocxExtractor._extract_run`

*comentário, linha 440*

~~~~text
bool() resolve o terceiro estado do DOCX: None ("herda do
estilo") vira False, como documentado no topo do módulo.
~~~~

### `_branch`

*docstring, linha 452*

~~~~text
O ramo de um ``mc:AlternateContent`` que se lê: o ``mc:Choice`` (o ``mc:Fallback`` repete o mesmo conteúdo em
outro formato) e, se não há, o ``mc:Fallback``.
~~~~

### `_text_boxes`

*docstring, linha 463*

~~~~text
As caixas de texto (``w:txbxContent``) do parágrafo, as mais externas, em ordem; as aninhadas são achadas
quando se extraem os parágrafos da caixa que as contém.
~~~~

### `_unread_parts`

*docstring, linha 484*

~~~~text
As partes do DOCX cujo texto não é lido (cabeçalhos, rodapés, notas de rodapé e de fim), cada uma com texto:
nada some em silêncio. Uma parte sem texto (os separadores das notas, um cabeçalho em branco) não conta.
~~~~

### `_vertical_align`

*docstring, linha 509*

~~~~text
O ``w:vertAlign`` do run. O ``python-docx`` responde ``True`` só para
o valor pedido, e ``None`` quando o run não tem o elemento (herda do
estilo, que não é resolvido — como o negrito).
~~~~

### `_half_points`

*docstring, linha 556*

~~~~text
O ``w:val`` inteiro de ``w:rPr/w:<name>`` (meios-pontos), ou ``None``
se o run não o declara (herda do estilo) ou o valor não é um inteiro.
~~~~

### `_infer_vertical_align`

*docstring, linha 571*

~~~~text
Os runs do parágrafo, com a posição vertical inferida onde a regra
acima se aplica. ``items`` são pares (run, ``w:r`` de origem).
~~~~

### `_surrounding_size`

*docstring, linha 601*

~~~~text
O tamanho do trecho de texto **não deslocado** mais próximo **que declara o tamanho**: o vizinho imediato
primeiro (antes e depois, a cada distância), e adiante enquanto o vizinho herda o tamanho do estilo
(sem ``w:sz``). ``None`` se nenhum declara.
~~~~

## `extraction/docx_numbering.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Numeração automática do Word (``w:numPr``): o número que o Word desenha e que não está no texto do parágrafo.

Numa lista numerada automaticamente o "1)" não é caractere do arquivo, e sem ele o parser não acha marcador nenhum.
``AutoNumbering`` lê ``numbering.xml`` e reconstrói o rótulo de cada parágrafo numerado, na ordem do documento, para
o extrator pôr o rótulo no começo do texto como se tivesse sido digitado (e o parser marcar o exercício, em
``issues``, como "numeração automática lida").

O que é lido: formato decimal, decimal com zero, letra (a, b... aa) e romano, minúsculos e maiúsculos; ``w:start``;
``w:startOverride`` (``w:lvlOverride`` da ``w:num``); níveis (``%1.%2``; um nível mais raso que avança zera os mais
fundos); ``w:numPr`` no parágrafo e, na falta, o do estilo (e dos estilos de que ele herda); ``numId`` 0 desliga.
O que **não** é lido: marcadores (bullet) e formatos sem número (``none``), que não viram texto; a numeração ligada ao
nível de um estilo de título pelo ``w:pStyle`` do próprio nível (sem ``w:numPr`` no estilo); formatos de outros
alfabetos (grego, hebraico, chinês...), que ficam sem rótulo.
~~~~

*comentário no fim da linha, linha 28*

~~~~text
uma cadeia de estilos com ciclo não pode travar a leitura
~~~~

### `qn`

*docstring, linha 24*

~~~~text
``"w:p"`` -> ``"{namespace}p"``: sem importar o python-docx, que é opcional (extra ``docx``).
~~~~

### `_Abstract`

*comentário no fim da linha, linha 42*

~~~~text
o último valor de cada nível, até aqui no documento
~~~~

### `format_number`

*docstring, linha 76*

~~~~text
O número escrito no formato do nível, ou ``None`` se o formato não é um dos lidos.
~~~~

### `AutoNumbering`

*docstring, linha 90*

~~~~text
Os rótulos da numeração automática de um documento, parágrafo a parágrafo, **na ordem do documento**.
~~~~

### `AutoNumbering.__init__`

*comentário no fim da linha, linha 94*

~~~~text
numId -> (abstractNumId, {nível: startOverride})
~~~~

### `AutoNumbering._style_numbering`

*docstring, linha 137*

~~~~text
(numId, ilvl) do estilo ou do primeiro estilo de que ele herda que os traz.
~~~~

### `AutoNumbering.label`

*docstring, linha 154*

~~~~text
O rótulo do parágrafo ("1)", "a)", "1.2."), ou ``None`` se ele não é numerado (ou é marcador).

Chamar **uma vez por parágrafo, na ordem do documento**: o rótulo depende dos anteriores.
~~~~

*comentário no fim da linha, linha 179*

~~~~text
o primeiro uso desta lista recomeça nos níveis com startOverride
~~~~

*comentário no fim da linha, linha 184*

~~~~text
um nível mais raso que avança zera os mais fundos
~~~~

*comentário no fim da linha, linha 188*

~~~~text
marcador ou formato não lido: o contador avançou, mas não há número para escrever
~~~~

## `extraction/pdf.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Extração de conteúdo de arquivos PDF.

Esta camada só lê o arquivo físico: devolve os parágrafos remontados
(ver ``pdf_reflow.py``) com negrito/itálico inferidos da fonte de cada
trecho. Não identifica exercícios, enunciados ou alternativas — isso é
responsabilidade da camada ``parsing``, que só se encontra com este
extrator no ``pipeline``: nenhum dos dois conhece o outro (não importa
nada de ``parsing/``; ver ``tests/unit/test_extraction_architecture.py``).

``PyMuPDF`` é uma dependência opcional (extra ``pdfin``). Ela é dual
licenciada AGPL v3 / comercial (Artifex); este projeto usa a AGPL —
decisão tomada e documentada. Não confundir com ``pdfcheck`` (``pypdf``),
usado só para **conferir** o PDF de **saída** gerado pelo LibreOffice: um
propósito completamente diferente deste módulo, que **lê** um PDF de
entrada.

Sem OCR: um PDF escaneado (sem texto extraível) é rejeitado com uma
mensagem amigável, e não silenciosamente processado como um documento
vazio — ver ``ScannedPdfError`` e ``_check_not_scanned``.

A ordem de leitura usada é a ordem **nativa** dos blocos do PyMuPDF
(``page.get_text("dict")``, sem ``sort=True``): os produtores de PDF bem
comportados (Word, Google Docs, LibreOffice) emitem o conteúdo na ordem
lógica do documento, mesmo com colunas — e isso já acerta a ordem de
leitura em documentos de duas colunas testados na investigação que
precedeu esta versão. Um agrupamento manual por posição horizontal foi
avaliado e descartado como caminho de produção (ver a investigação);
não há código ativo para isso nesta versão, só esta nota.

Negrito e itálico são inferidos do **nome da fonte** de cada ``span``
(substring "Bold"/"Italic", sem diferenciar maiúsculas de minúsculas) —
o mesmo tipo de inferência que ``extraction/docx.py`` faz a partir de
``run.bold``/``run.italic``, mas por um caminho diferente porque um PDF
não tem a noção de herança de estilo do DOCX.

Limitação conhecida: um negrito "falso" (fonte regular desenhada em
negrito pelo próprio aplicativo de origem, sem usar uma fonte de peso
diferente) não é detectado, porque não há outro sinal confiável no PDF
além do nome da fonte.

Limitação conhecida: um "gabarito" no fim do documento, no formato
"1. <resposta>", é indistinguível de um novo exercício para os padrões
de ``patterns.py`` — a mesma limitação, já documentada, de TXT e DOCX.
Esta versão não tenta reconhecer o fim da lista de exercícios: confirmado
contra documentos reais no relatório da Fase 1.

Limitação conhecida: um documento que numera os exercícios pela palavra
inteira "Exercício N." (sem abreviar, com o acento), em vez de "N.",
"N)" ou "Questão N", não bate com nenhum padrão de ``patterns.py`` — o
documento inteiro vira preâmbulo, sem erro, mas também sem nenhum
exercício reconhecido. Confirmado num PDF real de validação da Fase 1
(apostila com "Exercício 1.", "Exercício 2.", ...); a mesma limitação já
documentada para a numeração automática do Word, agora também observada
em PDF, com uma palavra diferente da já reconhecida ("Questão").

Limitação conhecida: hifenização de quebra de linha. Um PDF que quebra
uma palavra no fim da linha com hífen de justificação ("exer-" numa
linha, "cício" na próxima) não é desfeito pela remontagem de parágrafo:
o hífen e o espaço inserido entre as linhas ficam no texto ("exer-
cício"), porque esta versão não tenta decidir se um hífen de fim de
linha é de justificação ou faz parte da palavra (um "guarda-chuva"
quebrado no meio seria desfeito incorretamente). Não corrigido nesta
versão.

Imagens (Fase 2): uma imagem (bloco de tipo 1 do PyMuPDF) ocupa um
parágrafo próprio, com um único ``ImageRun``, na posição em que aparece
na ordem nativa — mesmo tratamento para uma foto comum e para uma
fórmula colada como imagem pequena (a distinção não importa aqui, como
no DOCX). Os bytes, a extensão (``ext``) e o tamanho de exibição (da
``bbox`` do bloco, convertido para EMU) vêm direto do bloco; imagens
com os mesmos bytes são deduplicadas em ``RichRawDocument.images``, uma
vez por arquivo, como no DOCX. Uma imagem com máscara de transparência
(SMask) é composta com ela e sai como PNG com alfa — ver
``_compose_with_mask``. Uma imagem em formato que o Word não aceita (JPEG
com o marcador da Adobe, JPEG CMYK, JPEG 2000) vira PNG, decodificada pelo
objeto do PDF — ou JPEG de qualidade 95, se o PNG passar de 2 MiB e não
houver transparência: o único caso de compressão com perda. Ver
``_ImageCollector`` e ``_encode``.

Fonte de matemática (Fase 2): um ``span`` cuja fonte está em
``_MATH_FONTS`` (CambriaMath, STIX, LM Math*, CM* de LaTeX/pdfTeX — e
Symbol, com a condição descrita adiante)
**não** é descartado — o texto é mantido como ``TextBlock``, porque ele
pode estar majoritariamente correto. Mas ``RawRun.is_math_font`` fica
marcado, e é isso (não o bloco) que o parser usa para sinalizar e
**rebaixar a confiança** do exercício: o risco aqui não é "faltou
conteúdo", é "o conteúdo pode estar errado e parecer certo" — diferente
do sobrescrito/subscrito inferido (que só sinaliza, sem rebaixar).
Confirmado contra um documento real: "320 m/s" sai como "320 m s⁄ ",
com a barra de fração (U+2044) em vez de "/" e espaçamento quebrado —
texto que parece plausível, mas está incorreto.

Decisão: um ``span`` de fonte de matemática **não** herda negrito/itálico
da inferência por nome de fonte. O nome de uma fonte de matemática quase
sempre contém "Italic" (a variável é tipograficamente itálica por
natureza, não ênfase — ``LMMathItalic10-Regular``), e aplicar a mesma
regra confundiria itálico de fórmula com itálico de conteúdo: em
``C6E1.pdf`` (documento real de validação), **100% dos 695 trechos
itálicos** eram, na verdade, fonte de matemática — nenhum itálico de
conteúdo de verdade no documento. ``is_math_font`` já sinaliza e rebaixa
a confiança; manter ``is_bold``/``is_italic`` falsos nesse caso evita que
o Word exportado saia com negrito/itálico que não tem relação com o
estilo do texto, só com a fórmula estar em fonte diferente.

Decisão: a família ``Symbol`` (``Symbol``, ``SymbolMT``) só marca fonte
de matemática quando o span tem algum caractere que não seja controle,
uso privado nem espaço. Nos documentos reais de validação, todos os spans
em SymbolMT eram marcador de lista (caracteres de controle) ou o símbolo
de grau (``°``, no código privado U+F0B0) — nenhum era fórmula, e todos
rebaixavam a confiança do exercício à toa. Uma fonte que já é matemática
pelo nome (``LMMathSymbols10``, que também contém "symbol") não passa por
essa condição.

Decisão: além da fonte, um span com caracteres do alfabeto matemático do
Unicode (U+1D400–U+1D7FF, as letras itálicas de fórmula) é trecho de
fórmula em qualquer fonte — num PDF real de validação, "cm/s" saiu como
"𝑐𝑚𝑠" em DejaVuSerif. Gera o mesmo aviso, com o mesmo texto (o resumo
de avisos repetidos da interface os agrupa juntos), e a mesma confiança
média. Só esse intervalo: uma letra grega comum ("α", U+03B1) ou um "√"
numa fonte comum continuam texto comum.

Elementos repetidos de página: cabeçalho, rodapé, número de página e
imagem decorativa (a barra gráfica do cabeçalho) que se repetem nas
margens são retirados do fluxo antes da remontagem de parágrafo — sem
isso, o rodapé colava no fim do enunciado e a barra virava "imagem do
exercício" (em C6E1: 195 imagens decorativas e 65 linhas de rodapé dentro
de exercícios). Os critérios estão em
``pdf_page_elements.py``. Nada some em silêncio: cada retirada vai para
``RichRawDocument.discarded`` (e daí para o JSON, em
``discarded_page_elements``), uma entrada por forma normalizada — "1 /
52" ... "52 / 52" são uma entrada só —, com a contagem, a página de cada
ocorrência e o texto exato da primeira como exemplo; uma imagem retirada
continua em ``images``.

A faixa de margem é de 12% de cada borda para texto e de 15% para
imagem: o filete decorativo logo abaixo do título dos slides das
apostilas LaTeX de validação fica entre 12,3% e 13,2% da altura, e com
12% continuava entrando nos exercícios como imagem (49 ocorrências em
C6E1). Medido nos 16 PDFs de validação, os 15% não retiram mais nada.

Decisão: uma linha só de dígitos na faixa de margem só conta como
número de página se ``número − índice da página`` for constante entre as
ocorrências — um número de página avança junto com a página. Antes disso,
um número de seção sozinho no alto da página ("2", acima de "Isomeria
geométrica") e um dígito solto de conteúdo perto da borda (um "3" de uma
resposta do gabarito, a 88,5% da altura) saíam do texto junto com os
números de página; medido em dois documentos próprios de validação.

Limitação conhecida: o tipo "número de página" é só para a linha feita só
de dígitos; um contador como "3 / 52" ou "Página 3 de 234" é retirado do
mesmo jeito, mas registrado como cabeçalho/rodapé.

Limitação conhecida: o cabeçalho repetido "Exercício N. (fonte) I",
"Exercício N. (fonte) II"... no topo de cada página em que uma questão
continua (apostilas LaTeX de múltiplas páginas por exercício) bate com
o padrão de "Exercício N" a cada página — fragmentando uma única questão
em vários exercícios de **mesmo identificador**, cada um só com as
alternativas que couberam naquela página. Confirmado contra documentos
reais (C6E1, C6E2). Não corrigido: o parser não tenta reconhecer
continuação de página.

Limitação conhecida: numeração hierárquica de exercício ("1.1", "1.2",
"2.1"...) não bate com nenhum padrão de ``patterns.py`` (que exige o
número seguido diretamente de pontuação final ou fim de linha — "1.1"
tem um dígito logo após o ponto). Confirmado num documento próprio de
validação ("Matemática Básica", ~49 exercícios reais nesse formato,
0 reconhecidos). Não corrigido.

Limitação conhecida: seções "Soluções"/gabarito que restituem a mesma
numeração do "Enunciados" (a mesma questão, duas vezes, com identificador
igual) duplicam a contagem de exercícios e disparam o aviso de
"identificador duplicado no documento" em cada par — comportamento já
documentado para gabarito no fim do documento, confirmado aqui também
para o padrão "lista completa de novo, com as respostas". Não corrigido.

Decisão: um caractere que sairia como controle proibido no XML 1.0 (abaixo
de U+0020 fora tab/LF/CR, U+FFFE, U+FFFF — ver ``domain/xml_text.py``)
vira U+FFFD no texto, com a posição registrada em
``RawRun.unmapped_offsets``; o parser avisa no exercício quantos foram
trocados e rebaixa a confiança para média. Sem a troca, a exportação para o
Word caía no primeiro deles. O que foi retirado como elemento repetido de
página não passa pela troca: não vai para o Word, e fica registrado como
está no arquivo.

Limitação conhecida: esses caracteres vêm de fontes sem mapa ``ToUnicode``
cujo código não tem nome de glifo que o MuPDF reconheça — e ele devolve o
próprio código. Medido em três documentos de validação (100 ocorrências,
``experiments/pdf_controle``): subconjuntos da SymbolMT gravados pelo
InDesign (renumerados por objeto de fonte: o mesmo código é "−" num e "+"
noutro), a CMEX10 do LaTeX (sem ``/Encoding``) e as fontes Type3 em bitmap
do pdfTeX (sem nome de fonte, glifos ``aNN``). Uma tabela fixa por fonte
resolveria só 34 dos 100 casos (a CMEX10); com o nome do glifo na chave,
63; o resto exigiria adivinhar a codificação T1 das Type3. E mesmo
resolvidas, as peças de delimitador alto — parênteses, colchetes e barras
montados em pedaços, 34 das 100 — não se remontam em texto corrido. Não
corrigido: o símbolo some (vira U+FFFD) e o exercício fica sinalizado.
~~~~

*comentário, linha 252*

~~~~text
O que o PyMuPDF levanta ao abrir um arquivo inexistente, vazio, corrompido
ou que não é um PDF válido — classes próprias da biblioteca, não as
exceções nativas do Python de mesmo nome (``pymupdf.FileNotFoundError``
não é o ``FileNotFoundError`` embutido).
~~~~

*comentário, linha 258*

~~~~text
O que o PyMuPDF levanta ao decodificar uma imagem que não consegue ler:
``FzErrorBase`` (formato, argumento) não deriva de ``RuntimeError``, e um
xref inválido é ``ValueError``.
~~~~

*comentário, linha 265*

~~~~text
Média de caracteres extraíveis por página, no **documento inteiro** (não
por página isolada: uma capa com código de barras e pouco texto, só, daria
falso positivo). Medido na investigação e confirmado contra os documentos
de validação da Fase 1: um PDF escaneado mede 0; os documentos de texto
normal da validação ficaram entre ~300 e ~2300. O limite fica bem abaixo
da faixa real, com folga.
~~~~

*comentário, linha 337*

~~~~text
Fontes de matemática conhecidas (substring, sem diferenciar maiúsculas de
minúsculas para as de nome comum; "CM" de LaTeX/pdfTeX fica restrito às
famílias de matemática do Computer Modern — "CMMI"/"CMSY"/"CMEX" —, nunca
ao texto comum do mesmo conjunto, "CMR"/"CMSS"/"CMTT"). Confirmado contra
documentos reais de validação: "CambriaMath" (Word/Office) e
"LMMathItalic*"/"LMMathSymbols*" (Latin Modern Math, LaTeX/XeLaTeX).
~~~~

*comentário, linha 345*

~~~~text
AMS (MSAM: ⩾ ⩽; MSBM: o "R" de ℝ), Euler, símbolos de LaTeX e das famílias
de matemática do TeX (txfonts, pxfonts, mathdesign): nunca texto corrido.
~~~~

*comentário, linha 349*

~~~~text
As famílias de texto do Computer Modern (a romana CMR, o negrito CMBX, o itálico
CMTI, CMSL, CMSS...): dentro de uma fórmula de um documento cujo corpo **não** é
Computer Modern, são matemática — os dígitos, o "+" e os parênteses de uma fórmula
LaTeX vêm em CMR. A máquina de escrever (CMTT) é texto em qualquer documento.
~~~~

*comentário, linha 356*

~~~~text
A família Symbol ("Symbol", "SymbolMT") também serve para fórmula, mas é
usada para muita coisa que não é: nos PDFs reais de validação, todos os
spans em SymbolMT eram marcador de lista (caracteres de controle, U+0014 a
U+001F) ou o símbolo de grau (U+F0B0, de uso privado). Ver
``_has_symbol_content``.
~~~~

*comentário, linha 363*

~~~~text
Categorias Unicode que não são símbolo visível: controle e uso privado.
~~~~

*comentário, linha 381*

~~~~text
Alfabeto matemático do Unicode (Mathematical Alphanumeric Symbols): as
letras e dígitos de fórmula — "𝑐𝑚𝑠", "𝜆", "𝐹". Num PDF real de validação,
"cm/s" saiu assim em DejaVuSerif, uma fonte comum.
~~~~

*comentário, linha 427*

~~~~text
--- símbolos que o PDF desenha em pedaços ------------------------------------------
~~~~

*comentário no fim da linha, linha 429*

~~~~text
a barra de negação (CMSY10, largura zero)
~~~~

*comentário, linha 430*

~~~~text
Em LaTeX, ``\neq`` é ``\not`` e ``=``: a barra é um caractere de largura zero
na CMSY, escrito **antes** da relação, e o PDF traz os dois em sequência. Como
caractere combinante, a barra se prendia ao símbolo da frente: "q ≠ 1" saía "q̸ = 1".
Cada relação, com a negada correspondente (Unicode).
~~~~

*comentário, linha 439*

~~~~text
MSBM (as letras do "quadro-negro" do AMS): o código do "R" é o glifo ℝ. Só as
maiúsculas são letras (as minúsculas são símbolos do AMS, que o MuPDF já traduz).
~~~~

*comentário, linha 568*

~~~~text
--- recortes de região (fórmulas) -------------------------------------------------
~~~~

*comentário, linha 570*

~~~~text
O recorte: resolução fixa, com teto de pixels no lado maior (uma figura de
meia página, a 200 dpi, tem ~1700 px), e uma margem pequena em volta. 200
dpi (e não 250) e cinza quando o recorte não tem cor: no roteiro LaTeX de
validação, o Word com os recortes passou de 7x para ~4x o tamanho do Word só
com texto, sem perder a leitura de uma fórmula impressa.
~~~~

*comentário, linha 628*

~~~~text
--- títulos de seção -------------------------------------------------------------
~~~~

*comentário, linha 630*

~~~~text
Um título de seção ("Exercícios – Soluções", numa caixa verde do LaTeX): um bloco
curto em que todo o texto visível está em negrito. Com a fonte maior que a do
corpo (``TITLE_SIZE_RATIO``) basta; no tamanho do corpo, só sem os dois-pontos de
um rótulo ("Resposta:", "Solução:"), que não abre uma seção.
~~~~

*comentário no fim da linha, linha 635*

~~~~text
título de fonte maior sem negrito: mais curto
~~~~

*comentário no fim da linha, linha 652*

~~~~text
o bit de negrito de ``span["flags"]`` no PyMuPDF
~~~~

*comentário, linha 719*

~~~~text
--- ligaturas e aspas de fontes TeX sem ToUnicode ------------------------------------
~~~~

*comentário, linha 721*

~~~~text
Um LaTeX com a codificação T1 (os pacotes de fonte com acentos prontos: Latin
Modern, cm-super) e fontes de bitmap (dvips, Type3 sem nome e sem ToUnicode) deixa o
PyMuPDF sem como traduzir os códigos abaixo de 0x20: a ligatura "fi", as aspas e o
travessão saem como caracteres de controle (U+FFFD, com aviso). A codificação T1 é
conhecida e fixa; o que fica a decidir é se o documento é T1. A evidência: uma
fonte Type3 sem ToUnicode, com glifos nomeados pelo código ("a233", o dvips), que usa
códigos a partir de 0xC0 (as letras acentuadas prontas): o OT1 só tem 128 códigos,
e a letra acentuada dele é um acento e uma letra separados. Confirmado no C5 - TEORIA
olhando o PDF: os códigos 0x10 e 0x11 desenham aspas duplas de abertura e de fecho,
0x15 e 0x16 o travessão curto e o longo, e 0x1C o "fi" (a largura dele é 1,11 da do
dígito, a do "fi" do Computer Modern).
~~~~

*comentário, linha 733*

~~~~text
O texto restaurado expande a ligatura em letras ("fi", e não o "ﬁ" do Unicode), para
continuar pesquisável.
~~~~

*comentário no fim da linha, linha 740*

~~~~text
daqui, o T1 tem as letras acentuadas prontas (o OT1 não tem código >= 0x80)
~~~~

*comentário, linha 847*

~~~~text
A fonte das peças de símbolo extensível do TeX (CMEX10): a soma, o produto, os
radicais, as chaves e os parênteses grandes saem do PDF como a letra do código.
~~~~

*comentário, linha 856*

~~~~text
Os motivos de o texto de uma fórmula inline não ser confiável (``Region.unresolved``).
~~~~

*comentário, linha 1348*

~~~~text
Os formatos que o ``python-docx`` reconhece ao inserir uma imagem no Word,
com a mesma tabela de assinaturas dele (``docx.image.SIGNATURES``): o JPEG
só com "JFIF" ou "Exif" no byte 6. ``tests/unit/test_pdf_image_formats.py``
confere que as duas tabelas não divergem.
~~~~

*comentário, linha 1392*

~~~~text
Acima disto, uma imagem convertida sem transparência vai como JPEG: as duas
capas CMYK de um PDF real de validação viravam PNG de 27,8 e 25,1 MiB (o
Word exportado tinha 70,7 MiB, contra 26 MiB das 28 imagens originais).
~~~~

*comentário, linha 1396*

~~~~text
Qualidade do JPEG nesse caso (``Pixmap.tobytes(jpg_quality=...)``, de 0 a 100).
~~~~

*comentário, linha 1799*

~~~~text
Uma linha só de número com ponto ("1.", "12)"): o fim de uma frase que continua na página seguinte, ou um marcador.
~~~~

*comentário no fim da linha, linha 1801*

~~~~text
a frase parou no meio: termina em letra minúscula ou vírgula
~~~~

### `PdfReadError`

*docstring, linha 275*

~~~~text
O arquivo não pôde ser lido como um PDF válido.

Erro do projeto (não do PyMuPDF) para que quem usa o extrator — a CLI,
por exemplo — o trate sem conhecer as exceções da biblioteca. A
exceção original fica em ``__cause__``.
~~~~

### `ScannedPdfError`

*docstring, linha 284*

~~~~text
O PDF não tem texto extraível (provavelmente escaneado/só imagem).

Esta versão não faz OCR: um documento assim falha de forma clara em
vez de produzir um resultado vazio sem explicação.
~~~~

### `EncryptedPdfError`

*docstring, linha 292*

~~~~text
O PDF está protegido por senha (``doc.needs_pass``).

Verificado **antes** de ``_check_not_scanned``: um PDF criptografado
não abre nenhuma página sem a senha (o PyMuPDF levanta ``ValueError``
ao tentar), e mediria 0 caractere/página — a mesma métrica de um PDF
escaneado, mas por um motivo completamente diferente. Sem esta
checagem, o usuário veria "parece ser um PDF escaneado" para um
documento que na verdade tem texto normal, só protegido.
~~~~

### `_check_not_scanned`

*docstring, linha 314*

~~~~text
Rejeita um PDF sem texto extraível, antes de montar qualquer bloco.

Passagem rápida e separada da extração estrutural (``get_text()`` sem
``"dict"``): só conta caracteres, para decidir se vale a pena
continuar.
~~~~

### `_has_symbol_content`

*docstring, linha 368*

~~~~text
O span tem ao menos um caractere que não é controle, uso privado nem
espaço — o que um marcador de lista ou um grau em Symbol nunca têm.

O espaço não conta: " \x1f" (espaço + marcador) chegou assim num PDF
real, e um espaço não diz nada sobre ser fórmula.
~~~~

### `_is_math_font`

*docstring, linha 392*

~~~~text
Trecho de fórmula: pela fonte, ou — em qualquer fonte — por ter
caracteres do alfabeto matemático do Unicode. Os dois casos dão o mesmo
``is_math_font``, e daí o mesmo aviso e a mesma confiança média.
``tex_roman_is_math`` (``_tex_roman_is_math``) liga as famílias de texto do
Computer Modern, que só são matemática se o corpo do documento é outra fonte.
~~~~

*comentário, linha 403*

~~~~text
Só depois das outras: "LMMathSymbols10" também contém "symbol", e é
matemática pelo nome, seja qual for o conteúdo.
~~~~

### `_span_formatting`

*docstring, linha 409*

~~~~text
Negrito, itálico e fonte-de-matemática de um ``span``, pelo nome da
fonte (e, só na família Symbol, também pelo texto).

Um ``span`` de fonte de matemática **não** herda negrito/itálico desta
inferência: o nome de uma fonte de matemática quase sempre contém
"Italic" (a variável é tipograficamente itálica por natureza —
``LMMathItalic10-Regular``), e aplicar a mesma regra confundiria
itálico de fórmula com itálico de conteúdo (ver o docstring do
módulo). O trecho fica só com ``is_math_font`` marcado; quem decide o
que fazer com ele é o parser, não a formatação por conta própria.
~~~~

### `_blackboard`

*docstring, linha 443*

~~~~text
ℂ, ℍ, ℕ, ℙ, ℚ, ℝ e ℤ têm nome próprio no Unicode; as outras, do alfabeto matemático.
~~~~

### `_next_char`

*docstring, linha 457*

~~~~text
A posição do próximo caractere que não é espaço, a partir de ``start`` no
trecho ``span``, passando para os trechos seguintes da linha.
~~~~

### `_previous_char`

*docstring, linha 468*

~~~~text
O caractere imediatamente antes de ``end`` no trecho ``span`` (pulando os
trechos vazios); um espaço no meio desfaz a ligação, e dá ``None``.
~~~~

### `_recomposed_texts`

*docstring, linha 481*

~~~~text
O texto de cada trecho de uma linha, com os símbolos que o PDF desenha em
pedaços recompostos: a barra de negação (U+0338) some e a relação vizinha vira
a negada (``=`` → ``≠``), e as maiúsculas da MSBM viram as letras do
quadro-negro. A barra que não acha relação perto fica como está (é de uma
fonte de matemática, e o aviso do trecho a cobre). A barra é do caractere que **vem depois**: se esse
existe e não está na tabela (um símbolo que ela não traz), a barra **não** passa para a relação que a
precede (``f(x) = ̸ξ`` não vira ``f(x) ≠ ξ``): fica no lugar. Só se nada vem depois dela na linha é que a
barra, escrita depois da relação, a nega.
~~~~

*comentário no fim da linha, linha 495*

~~~~text
de trás para frente: tirar uma barra não desloca as de trás
~~~~

*comentário no fim da linha, linha 497*

~~~~text
a barra de uma fonte de texto é um acento, e fica
~~~~

*comentário no fim da linha, linha 500*

~~~~text
a barra escrita depois da relação, sem nada depois dela
~~~~

*comentário no fim da linha, linha 502*

~~~~text
a barra é do que vem depois, ou de nada: fica onde está
~~~~

### `_pdf_span`

*docstring, linha 510*

~~~~text
Um span do PyMuPDF com a formatação resolvida e o texto pronto para o
XML do Word: cada caractere inválido em XML 1.0 vira U+FFFD, com a
posição registrada.

A formatação vem do texto **original**: a regra da família Symbol
reconhece o marcador de lista justamente por ser só caractere de
controle, e U+FFFD já seria "conteúdo".
~~~~

*comentário, linha 520*

~~~~text
Toda posição de U+FFFD, a que a troca pôs e a que o próprio MuPDF devolve
para um glifo sem Unicode: nenhuma passa sem aviso.
~~~~

### `_text_block_lines`

*docstring, linha 530*

~~~~text
As linhas de um bloco de texto (tipo 0) do PyMuPDF, cada uma com seus
spans já com negrito/itálico/fonte-de-matemática resolvidos, e os símbolos
desenhados em pedaços recompostos (``_recomposed_texts``).
~~~~

### `_script_positions`

*docstring, linha 545*

~~~~text
O sobrescrito/subscrito de cada span de uma linha horizontal, pela geometria
(``pdf_scripts``). O marcador de exercício ou de alternativa do começo nunca é
script; uma linha girada não tem.
~~~~

### `_erase`

*docstring, linha 586*

~~~~text
Pinta de branco, no recorte, os pedaços de linhas de fora da região que
entraram nele (a ponta das letras da linha de cima, o fim da pergunta
logo acima de uma figura): o texto delas continua no fluxo, e a imagem
não pode repeti-lo pela metade.
~~~~

*comentário, linha 593*

~~~~text
O pixmap de um recorte guarda a origem na página (``pixmap.x``/``y``):
``set_rect`` usa essas coordenadas, e não as do recorte.
~~~~

### `_to_erase`

*docstring, linha 613*

~~~~text
Os pedaços das linhas de fora da região que entram no recorte e não
tocam nada dela (as linhas da região, os desenhos dela): o que
``_erase`` pinta de branco.
~~~~

### `_body_size`

*docstring, linha 640*

~~~~text
O tamanho de fonte do texto corrido: o mais comum, por caractere.
~~~~

### `_span_is_bold`

*docstring, linha 656*

~~~~text
Negrito pelo nome da fonte ou pelo bit de negrito dela: uma "MyriadPro-Black" (o título de seção de uma prova do SAS)
não tem "bold" no nome, mas a fonte se declara em negrito.
~~~~

### `_is_title_block`

*comentário, linha 671*

~~~~text
Uma linha só, curta, sem pontuação final e de fonte maior que a do corpo é título mesmo sem negrito (o "1. Congruências"
em 14,3 pt de uma fonte que não se declara em negrito).
~~~~

*comentário no fim da linha, linha 675*

~~~~text
sem nenhum trecho em negrito: "Gabarito" em negrito + texto comum não é
~~~~

### `_has_lead_title`

*docstring, linha 683*

~~~~text
A primeira linha do bloco é um título curto em negrito, de palavras de seção ("RESOLUÇÕES", "Gabarito comentado"), e o resto do
bloco não é (uma nota sob o título, no mesmo bloco): ela é um parágrafo à parte, e é o título.
~~~~

### `_is_large_title_block`

*docstring, linha 699*

~~~~text
O bloco é um título (``_is_title_block``) **e** de fonte maior que a do corpo.
~~~~

### `_gray_if_colorless`

*docstring, linha 709*

~~~~text
O recorte em tons de cinza quando ele não tem cor (os três canais
iguais em todo pixel — uma fórmula preta no papel branco): sem perda
nenhuma, e o PNG cai a um terço.
~~~~

### `_type3_codes`

*docstring, linha 746*

~~~~text
Os códigos que a fonte Type3 ``xref`` define, se ela é do tipo dvips (sem
ToUnicode e com ``/Differences`` só de glifos ``aNNN``); ``None`` se não é.
~~~~

### `_t1_type3_fonts`

*docstring, linha 772*

~~~~text
Os nomes das fontes de texto Type3 (dvips) de um documento T1: vazio se nenhuma
delas usa as letras acentuadas prontas do T1 (``T1_ACCENT_START``).
~~~~

### `_expand_t1`

*docstring, linha 786*

~~~~text
O texto com os códigos T1 restaurados, e o que foi restaurado, na ordem.
~~~~

### `_restore_font_codes`

*docstring, linha 800*

~~~~text
As páginas com os códigos T1 dos trechos de ``fonts`` restaurados. O trecho
restaurado guarda o texto original (``raw_text``, que a lista de retirados usa) e
o que foi restaurado (``restored``).
~~~~

### `_tex_roman_is_math`

*docstring, linha 829*

~~~~text
A romana do TeX (CMR) conta como matemática — os dígitos e o "+" de
uma fórmula LaTeX vêm nela — só se ela não for a fonte do texto corrido
do documento: num LaTeX com a romana padrão, a prosa inteira é CMR.
~~~~

### `unresolved_reasons`

*docstring, linha 865*

~~~~text
Por que o texto de uma fórmula inline **não** "resolveu bem": um U+FFFD (um
código que a fonte não mapeia), peças empilhadas em linhas separadas (numerador e
denominador, os limites de um somatório), uma peça de fonte de símbolos extensíveis
(a soma, os radicais) ou um símbolo de fonte de matemática em uso privado do
Unicode (sem mapeamento), ou uma moldura em volta dela que só o recorte leva.
Vazio: sem nenhum deles, e o texto fica.
~~~~

### `_PagePlan`

*docstring, linha 910*

~~~~text
O que fazer com cada linha da página: ``display`` leva a linha para
dentro de uma região (o parágrafo da região entra no lugar da primeira);
``inline`` marca os spans da linha com a região; ``before`` põe o
parágrafo de uma figura antes da linha (a primeira abaixo dela na
página); ``page_end``, no fim da página, se não há linha abaixo.
~~~~

*comentário, linha 921*

~~~~text
``after``: o parágrafo de uma figura vai **depois** de uma linha (a última da coluna, quando não há
linha da coluna abaixo da figura).
~~~~

*comentário, linha 924*

~~~~text
As linhas de texto dentro de um desenho que não virou figura: o texto fica, mas pode ser rótulo.
~~~~

*comentário, linha 926*

~~~~text
Frações empilhadas em fonte comum: ``fractions`` por linha do numerador (as peças a fundir) e
``absorbed`` pela linha do denominador (que entra na do numerador e sai do fluxo).
Cada peça: (span, início, fim, região, linha do denominador, último span do numerador, spans do denominador,
fim do último span do numerador — só a achada pela barra, cujo numerador tem vários spans).
~~~~

*comentário, linha 932*

~~~~text
As linhas órfãs (``pdf_orphans``): linhas curtas sob o texto de outra, num bloco à parte, que ninguém juntou.
~~~~

*comentário, linha 934*

~~~~text
Os parágrafos da página (``pdf_units``), com as linhas deles, e o parágrafo de cada linha: uma figura só ancora
na fronteira de um.
~~~~

*comentário, linha 938*

~~~~text
As âncoras das figuras, ainda sem o ajuste final: (região, parágrafo, "before"/"after", linha). Elas só se fixam
depois das frações (``_anchor_figures``), que dizem quais linhas são peças de outra.
~~~~

*comentário no fim da linha, linha 941*

~~~~text
as figuras laterais: emitidas na âncora, e não no primeiro rótulo
~~~~

### `_PagePlan.planned_regions`

*docstring, linha 945*

~~~~text
Toda região que o plano da página leva para o fluxo (as de ``display``, ``before``, ``after`` e
``page_end``), com o parágrafo de cada uma: a base do invariante "exatamente uma vez".
~~~~

### `_drawing`

*docstring, linha 960*

~~~~text
Um desenho do PyMuPDF (``page.get_drawings()``) no formato da geometria.
~~~~

### `_marker_runs`

*docstring, linha 982*

~~~~text
O marcador que abre uma fórmula em destaque, como texto, com a
formatação dos spans de onde ele vem (o último cortado no fim do
marcador), e um espaço depois, se faltar: "1." precisa dele para ser
reconhecido como marcador antes da imagem.
~~~~

### `_RegionBuilder`

*docstring, linha 1014*

~~~~text
Recorta as regiões de cada página e monta o parágrafo de cada uma.

``render(página, retângulo)`` devolve (retângulo recortado, bytes,
extensão) — em ``PdfExtractor.extract``, a página desenhada pelo PyMuPDF.
Sem ele (testes que montam páginas à mão), nenhuma região é criada.
~~~~

### `_RegionBuilder.plan`

*comentário, linha 1091*

~~~~text
Um rótulo de figura é da figura, mesmo que pareça fórmula ("C1").
~~~~

*comentário, linha 1104*

~~~~text
As linhas retiradas (elementos de página) já não estão em ``lines``; as de uma região em destaque ou de
uma figura, não entram. As de uma fórmula **inline cujo texto resolveu bem** entram: a fração é uma parte
da fórmula (a linha toda), e é reconstruída dentro dela (``Region.inside``). A inline não resolvida
(peças empilhadas, fonte de matemática) já sai como imagem no modo automático: a fração de peças curtas
não mexe nela, e a achada pela barra só dobra o denominador no numerador (``_plan_bar_fractions``).
~~~~

*comentário, linha 1114*

~~~~text
A barra decide primeiro: a fração com traço é a do traço, com o numerador inteiro ("2(p−1)(q−1)+1" sobre "3",
e não só o "q" que está sobre o "3"); a de peças curtas fica com o que não tem barra.
~~~~

### `_RegionBuilder._anchor_figures`

*docstring, linha 1122*

~~~~text
Fixa as âncoras das figuras. Uma figura nunca separa peças que andam juntas: a que ancoraria entre duas linhas
da **mesma fileira visual** (o "3" de "é 3" e o "15 = 1" ao lado dele, numerador e denominador de uma fração),
entre uma linha e o denominador (ou o fragmento órfão) dela, ou dentro de uma mesma fórmula, vai para depois da
cadeia inteira (ou, se ia antes, para antes dela).
~~~~

### `_RegionBuilder._plan_fractions`

*docstring, linha 1146*

~~~~text
As frações empilhadas em fonte comum (``pdf_fractions``): o denominador entra na linha do
numerador, com o numerador, numa região inline só delas — o texto fica no fluxo, e a saída do
Word escreve a fração (ou "a/b"); o recorte da região é guardado como nas outras fórmulas. Devolve as
linhas que as frações usaram.
~~~~

*comentário no fim da linha, linha 1155*

~~~~text
as duas peças de uma fração são da mesma fórmula, ou de nenhuma
~~~~

### `_RegionBuilder._plan_bar_fractions`

*docstring, linha 1178*

~~~~text
As frações achadas pela **barra** (``pdf_fraction_bars``): numerador e denominador de qualquer tamanho.
O denominador entra na linha do numerador (sai do fluxo como linha solta). Se as peças resolveram bem, a
fração vira uma região inline com ``fraction`` (o Word escreve ``m:f``; "a/b" em só texto), dentro da fórmula
inline que as contém, se há. Se alguma peça não resolveu (U+FFFD, símbolo sem mapeamento, peça de fonte de
matemática), **não se reconstrói**: a linha inteira vai como imagem (a fórmula inline que a contém, ou uma
nova), também no modo automático, e o parser avisa. Quando a estrutura empilhada era o único motivo de a
fórmula inline não resolver, ela deixa de ser "não resolvida": a fração já a explica.
~~~~

*comentário, linha 1229*

~~~~text
Sem o denominador (que ligava duas fileiras), a fórmula se refaz em fileiras: nenhuma empilhada, e a
estrutura que a marcava era a da fração.
~~~~

### `_RegionBuilder._plan_figure`

*comentário, linha 1281*

~~~~text
Uma figura AO LADO do texto (linhas que se sobrepõem a ela na vertical, em faixas disjuntas): fica depois do
último parágrafo que tem uma linha ao lado dela — a linha mais próxima acima a poria no meio de um parágrafo.
(Uma fórmula em destaque ao lado da figura também conta: a figura vem depois dela, e não entre a frase e a fórmula.)
~~~~

*comentário no fim da linha, linha 1308*

~~~~text
os rótulos dela não a põem no lugar do primeiro: ela fica onde a âncora diz
~~~~

*comentário, linha 1312*

~~~~text
Pela posição: antes da primeira linha (na ordem nativa) que começa
abaixo da figura; um rótulo lido antes dela a antecipa. Numa página de colunas, só contam as
linhas da **mesma coluna** (não as de largura de página, que vêm depois das duas colunas na
ordem de leitura): a primeira linha abaixo dela na ordem nativa
seria da coluna da esquerda, e a figura da direita iria parar lá. Sem linha abaixo na coluna, ela
vai depois da última linha da coluna que está acima dela.
~~~~

*comentário no fim da linha, linha 1326*

~~~~text
os rótulos a ancoram: uma linha de outra coluna, mais abaixo, a levaria para o lugar errado
~~~~

*comentário, linha 1329*

~~~~text
Só em fronteira de parágrafo: se a linha de baixo é a do meio de um, a figura vai para antes do começo
dele ou para depois do fim.
~~~~

### `_needs_png`

*docstring, linha 1369*

~~~~text
A imagem do bloco precisa virar PNG: tem máscara de transparência,
o Word não aceita os bytes, ou é um JPEG CMYK (4 componentes) — que pode
chegar com cabeçalho JFIF, aceito pelo ``python-docx``, mas com cores que
só o PDF sabe interpretar.
~~~~

### `_as_rgb_or_gray`

*docstring, linha 1382*

~~~~text
Sem canal alfa, e em cinza ou RGB — o que o PNG guarda. Qualquer outro
espaço de cor (CMYK, ``DeviceN``, ``Separation``, ICC...) vira RGB.
~~~~

### `_encode`

*docstring, linha 1401*

~~~~text
A imagem decodificada, sem alfa, em PNG (sem perda) — ou, se o PNG
passar de ``_PNG_SIZE_LIMIT``, em JPEG de qualidade ``_JPEG_QUALITY``:
o único caso de compressão com perda. Devolve os bytes e a extensão.
~~~~

### `_compose_with_mask`

*docstring, linha 1413*

~~~~text
A imagem com a sua máscara de transparência (SMask), como PNG com alfa.

Num PDF a imagem e a transparência dela são objetos separados: a forma
de uma fórmula colada costuma estar **só na máscara**, sobre uma base de
cor uniforme (preto). Sem compor as duas, a figura extraída é um
retângulo de uma cor só — foi o que se mediu num documento real, em que
"1 km" saía como um bloco preto.

``base`` é a imagem já decodificada (``_ImageCollector._decode``). A
máscara é a fonte da verdade do alfa: uma imagem de PDF não carrega
alfa própria, e quando a base chega com um canal alfa (artefato da
recodificação do PyMuPDF; nos documentos reais, sempre 255 de ponta a
ponta) ele é descartado. Uma base em outro espaço de cor (CMYK...) vira
RGB, porque PNG não guarda CMYK; uma máscara de resolução diferente da
base (o formato permite) é redimensionada para o tamanho dela.
~~~~

### `_ImageCollector`

*docstring, linha 1438*

~~~~text
Monta um ``ImageRun`` por bloco de imagem (tipo 1), deduplicando pelo
conteúdo de origem (imagem e máscara): a mesma figura (ou o mesmo pequeno
PNG de fórmula colada, repetido várias vezes no documento) entra uma vez
só em ``images`` — como no DOCX, que dedup pelo relacionamento; aqui não
há relacionamento, só os bytes.

O bloco já traz a máscara (``block["mask"]``, ausente quando não há
SMask), mas não o ``xref`` da imagem: ele vem de
``page.get_image_info(xrefs=True)``, casado pelo número do bloco.

Os bytes originais ficam quando o Word os aceita (PNG, GIF, BMP, TIFF,
JPEG com JFIF ou Exif — ``_word_accepts``) e não são um JPEG CMYK.
Qualquer outra coisa — JPEG com o marcador da Adobe, JPEG CMYK (mesmo com
cabeçalho JFIF), JPEG 2000 — vira PNG, sem perda: o
``python-docx`` recusava os JPEG Adobe de um PDF real de validação e
derrubava a exportação. A exceção é a foto grande: se o PNG passar de
``_PNG_SIZE_LIMIT`` (2 MiB) e a imagem não tiver transparência, vai como
JPEG de qualidade 95 (``_encode``) — só nesse caso há compressão com
perda. A imagem é decodificada **pelo objeto do PDF**
(``decode_object(xref)``), e não pelos bytes soltos: o PDF diz o espaço de
cor, e os bytes não. Nesse mesmo PDF, os JPEG "em tons de cinza" eram, no
PDF, o canal preto de um CMYK (``DeviceN``), em que 0 é sem tinta —
lidos pelos bytes, saíam invertidos (página preta, figura branca). Sem
xref (imagem embutida no fluxo da página), restam os bytes. Uma imagem
que nem assim decodifica não derruba nada: fica um ``ImageRun`` sem
bytes, com ``conversion_failed``, e o parser registra o motivo.
~~~~

### `_ImageCollector.collect`

*comentário, linha 1491*

~~~~text
Com transparência, sempre PNG: o JPEG não guarda alfa.
~~~~

### `_ImageCollector.crop`

*docstring, linha 1509*

~~~~text
Guarda o recorte de uma região (já codificado) e devolve (chave,
tipo). Dois recortes iguais — a mesma fórmula, desenhada igual — são
uma imagem só, como as imagens do PDF.
~~~~

### `PdfExtractor`

*docstring, linha 1524*

~~~~text
Lê um arquivo PDF e devolve sua estrutura física, já remontada em
parágrafos.

Levanta ``ImportError`` (com instrução de instalação) ao ser criado se
o PyMuPDF não estiver instalado; ``ScannedPdfError`` se o documento não
tiver texto extraível; ``PdfReadError`` se não puder ser aberto como
PDF.
~~~~

### `PdfExtractor.extract`

*comentário, linha 1554*

~~~~text
O documento fica aberto até as imagens serem coletadas: elas são
decodificadas pelo objeto do PDF (``_ImageCollector``).
~~~~

### `PdfExtractor.extract.probe`

*docstring, linha 1580*

~~~~text
A fração de pixels brancos da região, renderizada em tons de cinza e com ``masks`` fora da conta.
~~~~

### `_duplicate_lines`

*docstring, linha 1610*

~~~~text
As linhas ``(página, bloco, linha)`` que são cópia de outra, desenhada no mesmo lugar (``pdf_duplicates``).
~~~~

### `_repeated_elements`

*docstring, linha 1620*

~~~~text
As linhas ``(página, bloco, linha)`` e as imagens ``(página, bloco)``
que se repetem nas margens (ver ``pdf_page_elements.py``), mais as linhas que são cópia de outra no mesmo lugar:
elas também saem do fluxo e ficam registradas (``_duplicate_lines``).
~~~~

### `_decorative_images`

*docstring, linha 1648*

~~~~text
As imagens ``(página, bloco)`` que são decoração e não figura, com o tipo (``pdf_decor``). ``probe(página, caixa,
máscaras)`` é a fração de pixels brancos da região renderizada; sem ele, as molduras de cartão não se reconhecem.
~~~~

### `_DiscardRecorder`

*docstring, linha 1669*

~~~~text
Agrupa o que foi retirado: uma entrada por forma normalizada (ou
imagem), com a página de cada ocorrência, na ordem em que apareceram, e
o texto exato da primeira como exemplo.
~~~~

### `_DiscardRecorder.decor`

*docstring, linha 1687*

~~~~text
Uma imagem decorativa que não é figura (``pdf_decor``) ou uma cópia de texto (``pdf_duplicates``): nem os bytes
da imagem são guardados.
~~~~

### `_slice_span`

*docstring, linha 1713*

~~~~text
O pedaço ``[start, end)`` de um span, com as posições de caractere trocado (``unmapped_offsets``)
refeitas nele; o restaurado (``restored``) fica no pedaço que começa o span.
~~~~

### `_merge_fractions`

*docstring, linha 1730*

~~~~text
A linha do numerador com o denominador logo depois dele: o numerador (a palavra recortada do span, com
os spans do expoente, se tem), um espaço e o texto do denominador, todos marcados com a região da fração.
O texto é o mesmo de antes, com um espaço a mais entre as duas peças (que ficavam em parágrafos separados).
O que sobra na linha do denominador depois dele (a pontuação de fechamento, ``).``) volta ao fluxo, sem
região, logo depois da fração: o espaço solto que o PyMuPDF põe antes dela não volta. Se a linha do
denominador era de uma fórmula inline (``container_of``), a pontuação continua dela.
~~~~

*comentário, linha 1739*

~~~~text
Sem o fim do numerador nem os spans do denominador (a forma curta): um span só, e a linha toda.
~~~~

*comentário no fim da linha, linha 1747*

~~~~text
os spans do expoente, já levados para a região
~~~~

*comentário, linha 1760*

~~~~text
Um número misto ("2" e a fração "1/2" logo depois, sem espaço entre os trechos) não pode virar "21/2": o
espaço é acrescentado, fora da região (no Word em só texto, a fração é escrita no lugar dos blocos dela).
~~~~

*comentário no fim da linha, linha 1768*

~~~~text
o que sobra do último span do numerador, depois do fim dele
~~~~

*comentário, linha 1778*

~~~~text
A relação "numerador sobre denominador" fica no texto: "a/b", e "(a + b)/(c + d)" se há mais de um termo.
~~~~

### `_paragraph_text`

*docstring, linha 1805*

~~~~text
O texto do parágrafo, ou ``None`` se ele tem um objeto (imagem, equação, região) que não é texto.
~~~~

### `_join_page_continuations`

*docstring, linha 1813*

~~~~text
Uma linha só de número ("1.") no **topo de uma página**, logo depois de uma frase que ficou sem terminar no
fim da página anterior ("...do Encontro" / "1."), é o fim da frase, e não o marcador de um exercício: ela se
junta ao parágrafo anterior (com um espaço). Antes, virava um exercício de identificador duplicado, e o Word
a renumerava pela posição: o "1." original sumia e outro dígito aparecia. Cada condição é conservadora: o
anterior termina em minúscula ou vírgula (um ponto final, "?", ":" ou o fim de uma alternativa não contam), não
é título nem alternativa, e a linha é só o número.
~~~~

### `_extract_paragraphs`

*docstring, linha 1838*

~~~~text
Percorre os blocos de cada página na ordem nativa do PyMuPDF: um
bloco de texto (tipo 0) passa pela remontagem de parágrafo e pode
gerar mais de um ``RawParagraph``; um bloco de imagem (tipo 1) gera
um só, com um único ``ImageRun`` — preservando a posição relativa
entre texto e imagem.

Antes, separa os elementos repetidos de página: eles não entram em
nenhum parágrafo, e cada um fica registrado. Uma imagem retirada
continua em ``images`` (o registro aponta para ela).

Com ``render``, recorta as regiões de fórmula (ver ``pdf_regions.py``):
as linhas de uma fórmula em destaque saem do fluxo, e o parágrafo da
região — o marcador que abria a fileira, se havia, e a imagem — entra no
lugar da primeira delas; as de uma fórmula inline ficam, com os spans
marcados com a região. Devolve também as regiões.

Cada parágrafo leva a página (``RawParagraph.page``), e os de um bloco que é
um título de seção levam ``is_title`` (só com ``body_size``, o tamanho do
corpo: ``_body_size``).
~~~~

*comentário, linha 1870*

~~~~text
A rede de segurança: uma linha curta sob o texto de outra que ficou parágrafo próprio, sem destino (região,
fração, fragmento de fração), é marcada, e o exercício dela recebe o aviso.
(Sem recorte de região — ``render`` — não há geometria de linha para olhar, como em ``plan``.)
~~~~

*comentário no fim da linha, linha 1883*

~~~~text
é título; é título de fonte maior; a primeira linha é um título (e o parágrafo dela é o título)
~~~~

*comentário, linha 1884*

~~~~text
Um bloco que continua o anterior (o item "A) …" e as linhas recuadas dele, em dois blocos) é o mesmo parágrafo.
~~~~

*comentário, linha 1926*

~~~~text
O retirado não vai para o Word: fica registrado como
está no arquivo, sem a troca por U+FFFD.
~~~~

*comentário no fim da linha, linha 1942*

~~~~text
o denominador de uma fração: vai na linha do numerador
~~~~

*comentário no fim da linha, linha 1952*

~~~~text
só o primeiro trecho leva a marca: um trecho é uma linha na contagem
~~~~

*comentário no fim da linha, linha 1959*

~~~~text
(depois da fusão de frações, que refaz a linha)
~~~~

*comentário, linha 1977*

~~~~text
O invariante: toda região planejada da página sai, uma vez só. Uma que ninguém emitiu (a linha em que
estava pendurada foi retirada, ou nunca foi visitada) sai no fim da página, marcada: o parser avisa.
~~~~

### `_extract_paragraphs.flow`

*comentário no fim da linha, linha 1894*

~~~~text
só o parágrafo da primeira linha é o título; o resto do bloco é texto
~~~~

## `extraction/pdf_decor.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Imagens decorativas que não são figura: a arte de fundo da página e a moldura de cartão.

Um PDF de diagramação (InDesign) põe, atrás do texto de cada página, uma imagem do tamanho da página (a arte decorativa) e,
atrás de cada questão, um cartão com borda e sombra. Eles vêm do PyMuPDF como blocos de imagem comuns, e sem tratamento
cada um virava um parágrafo de imagem: no PDF de validação do 6º ano do SAS (32 páginas), 29 páginas saíam só com a arte de
fundo e cada questão ficava dentro de um retângulo preto.

Esta etapa só **decide**; quem retira e registra é ``extraction/pdf.py`` (``RichRawDocument.discarded``, uma mensagem só por
documento). Na dúvida a imagem fica.

- **fundo de página**: a imagem cobre 85% ou mais da área da página, ou 90% ou mais da largura **e** da altura, e está
  **atrás de texto**: tem linhas de texto sobre ela, de blocos que vêm depois dela na ordem de desenho. Uma imagem que cobre
  a página sem texto (uma página escaneada, uma figura de página inteira) é conteúdo, e uma que cobre o texto por cima não é fundo;
- **moldura de cartão**: a imagem tem **duas linhas de texto ou mais** sobre ela e o miolo dela é **quase vazio**: 90% ou mais
  dos pixels do miolo (a imagem menos 10% em cada lado: a borda e a sombra são a moldura, não o conteúdo), na página
  renderizada (``white_fraction``), estão perto do branco. O texto, as outras imagens menores e os desenhos pequenos que
  estão sobre ela são tirados da conta (são o conteúdo da questão, não o do cartão). Medido nas 70 imagens com duas linhas ou
  mais sobre elas do PDF do 6º ano do SAS: os cartões ficam em 94% a 100% (63 de 70), e as figuras de verdade, em 78% ou
  menos, com uma exceção: o recorte de jornal da questão 45, uma folha branca com sombra e o texto vivo por cima (94%), que
  também só enfeita. Medindo a imagem inteira, com a borda e a sombra, os cartões iam de 77% a 93% e se misturavam às
  figuras. O PyMuPDF entrega o cartão como imagem de tons de cinza (borda escura, miolo branco) **sem objeto de imagem** no
  PDF: é uma forma preta preenchida com opacidade 0,5 e mistura Multiply, e o bitmap perde a opacidade, de modo que saía
  um retângulo preto. Com texto por cima e nada dentro, ela só enfeita, e o texto dela é o da questão.
~~~~

*comentário no fim da linha, linha 31*

~~~~text
fração dos pixels perto do branco, fora o que está sobre ela
~~~~

*comentário no fim da linha, linha 32*

~~~~text
tom de cinza (0 a 255) a partir do qual o pixel conta como branco
~~~~

*comentário no fim da linha, linha 33*

~~~~text
fração de cada lado que é borda e sombra, não conteúdo
~~~~

*comentário no fim da linha, linha 34*

~~~~text
fração do cartão que sobra depois de tirar o que está sobre ele; menos que isso: sem opinião
~~~~

*comentário no fim da linha, linha 35*

~~~~text
um desenho maior que isto (da área do cartão) é a moldura dele, e não um conteúdo
~~~~

### `_inside`

*docstring, linha 40*

~~~~text
O centro de ``inner`` está em ``outer``.
~~~~

### `covers_page`

*docstring, linha 47*

~~~~text
A imagem cobre a página (a parte dela que cai fora da página não conta).
~~~~

### `text_lines_over`

*docstring, linha 57*

~~~~text
As caixas das linhas de texto dentro de ``bbox`` que são desenhadas **depois** do bloco de imagem.
~~~~

### `background_images`

*docstring, linha 69*

~~~~text
Os índices, em ``blocks``, das imagens de fundo da página: cobrem a página e têm texto desenhado sobre elas.
~~~~

### `white_fraction`

*docstring, linha 81*

~~~~text
A fração de pixels perto do branco numa renderização em tons de cinza (``width`` x ``height``, uma amostra por
pixel) da região ``clip`` da página, sem contar os pixels dentro de ``masks`` (caixas em pontos da página). ``None``
se sobra menos de ``FRAME_MIN_VISIBLE`` da região: não há o que medir.
~~~~

*comentário no fim da linha, linha 90*

~~~~text
a caixa está fora da região (um índice negativo fatiaria a linha pelo fim)
~~~~

### `card_frames`

*docstring, linha 114*

~~~~text
Os índices, em ``blocks``, das molduras de cartão: imagens com ``FRAME_MIN_LINES`` linhas de texto ou mais sobre
elas e quase vazias. ``probe(bbox, masks)`` é a fração de pixels brancos da região (``white_fraction``); ``skip`` são
as imagens já decididas (o fundo).
~~~~

*comentário no fim da linha, linha 131*

~~~~text
(uma imagem maior é outro cartão, não conteúdo deste)
~~~~

## `extraction/pdf_duplicates.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Texto desenhado duas vezes no mesmo lugar.

Um PDF de diagramação às vezes desenha o mesmo texto duas vezes, uma sobre a outra (um contorno e o preenchimento, uma
sombra, um balão de quadrinhos): no PDF de validação do 6º ano do SAS, "OI, PESSOAL!" e "PODEM ME CHAMAR", no quadrinho da
questão 4, saíam duas vezes cada um. A segunda cópia não é um texto a mais: é o mesmo texto no mesmo lugar.

Uma linha é cópia de outra da página quando tem **o mesmo texto** e a **caixa** dela se sobrepõe à da outra em 90% ou mais
(interseção sobre união). Fica a primeira, na ordem de desenho; as cópias saem do fluxo e ficam registradas
(``DiscardedKind.DUPLICATE_TEXT``, com as páginas), nunca em silêncio. O mesmo texto em **outro lugar** (uma palavra que se
repete na página) não é cópia.
~~~~

*comentário no fim da linha, linha 15*

~~~~text
interseção sobre união das caixas das duas linhas
~~~~

### `duplicate_lines`

*docstring, linha 29*

~~~~text
As linhas ``(bloco, linha)`` de uma página que copiam uma linha desenhada antes delas (ver o topo do módulo).
~~~~

## `extraction/pdf_fraction_bars.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Frações empilhadas achadas pela **barra**: só geometria, sem PyMuPDF.

``pdf_fractions`` acha a fração de peças curtas (um número sobre outro). Uma fração do LaTeX ou do Word tem um
numerador e um denominador de qualquer tamanho — ``(xA + xB) / 2``, ``D₁ / D``, ``m₁`` sob ``−1`` — e o que a
une é o traço entre eles (``get_drawings``: uma linha ou um retângulo finíssimo). Aqui a regra parte da barra:

- a **barra** é um traço horizontal fino (até ``FRACTION_BAR_MAX_THICKNESS``) de comprimento entre
  ``FRACTION_BAR_MIN_WIDTH`` e ``FRACTION_BAR_MAX_WIDTH``; uma régua ou linha de tabela mais longa não é;
- o **numerador** são as palavras de uma linha que estão dentro da extensão da barra e logo acima dela (a
  distância do pé do texto à barra, de ``FRACTION_BAR_NUM_GAP``); o **denominador**, as de uma linha logo abaixo
  (``FRACTION_BAR_DEN_GAP``). Cada um é centralizado na barra (``FRACTION_BAR_CENTER``), e a barra tem a largura
  da maior das duas peças, com uma folga (``FRACTION_BAR_WIDTH_SLACK``): o LaTeX e o Word a desenham assim;
- **exige texto acima E abaixo**: um sublinhado, uma régua de resposta ou o traço de um radical (texto de um lado
  só) não são fração, nem uma linha de tabela (fechada por traços verticais nas pontas), nem a linha de baixo
  que não cabe inteira na extensão da barra (um sublinhado seguido de outra linha de texto); nem uma **pilha de
  traços iguais** (as réguas entre as linhas de uma tabela têm a mesma extensão, uma sob a outra), nem peças de
  **texto corrido** (``FRACTION_BAR_MAX_LETTERS`` letras: uma célula, não uma fórmula);
- a linha do denominador é só o denominador, mais, no fim, a pontuação de fechamento que o PyMuPDF põe nela
  (``).``); uma linha com outra coisa ao lado (``p + y``: o denominador de uma fração e o numerador da seguinte)
  não é separada com segurança, e fica para o aviso de linha órfã;
- o marcador de exercício ou de alternativa, as linhas já numa região em destaque ou figura (``skip``) e as peças de
  uma fração de ``pdf_fractions`` ficam de fora.

Os expoentes e índices (``x²``, ``xA``) entram no texto das peças: em Unicode quando o Unicode os escreve (``x²``,
``D₁``), e como ``^{…}`` / ``_{…}`` quando não (o índice ``A`` de ``xA``). O Word os escreve como ``m:sSup`` e
``m:sSub``.
~~~~

*comentário no fim da linha, linha 40*

~~~~text
pt: o traço é fino (o do LaTeX tem altura 0 e largura de traço 0,4)
~~~~

*comentário no fim da linha, linha 42*

~~~~text
uma linha mais longa é régua, sublinhado de frase ou linha de tabela
~~~~

*comentário no fim da linha, linha 43*

~~~~text
do pé do numerador à barra, em alturas do texto (negativo: o pé passa da barra)
~~~~

*comentário no fim da linha, linha 45*

~~~~text
as peças se centram na barra: o centro difere até isto da largura dela
~~~~

*comentário no fim da linha, linha 46*

~~~~text
pt (ou 15% da barra): a barra tem a largura da maior peça
~~~~

*comentário no fim da linha, linha 47*

~~~~text
pt: a palavra pode passar da extensão da barra por isto
~~~~

*comentário no fim da linha, linha 49*

~~~~text
letras de uma peça: ``base · altura`` cabe; "Aprovado Sub Judice" (uma célula), não
~~~~

*comentário no fim da linha, linha 50*

~~~~text
outra barra de mesma extensão a menos de tantas alturas de texto (as linhas de uma
~~~~

*comentário, linha 51*

~~~~text
tabela se seguem; os itens "(a) D1/D", "(b) D2/D" de uma lista ficam mais longe): é tabela
~~~~

*comentário no fim da linha, linha 53*

~~~~text
pt: um traço vertical que encosta nas pontas da barra a fecha (célula de tabela)
~~~~

*comentário, linha 89*

~~~~text
--- as palavras de uma linha ---------------------------------------------------------------------------------
~~~~

*comentário, linha 154*

~~~~text
--- a busca -----------------------------------------------------------------------------------------------
~~~~

*comentário no fim da linha, linha 187*

~~~~text
a frase que continua depois do denominador tem texto desta vez maior que o dele
~~~~

### `thin_bars`

*docstring, linha 58*

~~~~text
Os traços horizontais finos e de comprimento de barra de fração.
~~~~

### `_closes_a_table`

*docstring, linha 68*

~~~~text
Um traço vertical fino encosta numa ponta da barra e a cruza na altura: a barra é aresta de uma célula. Ou
outra barra de mesma extensão, logo acima ou abaixo: as réguas entre as linhas de uma tabela.
~~~~

### `_line_words`

*docstring, linha 93*

~~~~text
(span, início, fim, retângulo estimado pela proporção de caracteres) de cada palavra da linha.
~~~~

### `_is_script`

*docstring, linha 107*

~~~~text
``"sup"`` ou ``"sub"`` se ``span`` é expoente ou índice colado em ``base`` (menor, com a linha de base
deslocada, perto), senão ``None``. Mesma regra de ``pdf_scripts``, pela linha de base do PDF.
~~~~

### `piece_text`

*docstring, linha 127*

~~~~text
O texto de uma peça (numerador ou denominador) a partir dos spans dela, em ordem: o expoente ou índice de
um span (``_is_script``) vira Unicode se o Unicode o escreve, senão ``^{…}`` / ``_{…}``. Os espaços se
normalizam (um só entre palavras, nenhum nas pontas).
~~~~

*comentário no fim da linha, linha 137*

~~~~text
um operador não tem expoente nem índice: o "1" depois do "−" é o outro termo
~~~~

### `_numerator`

*docstring, linha 162*

~~~~text
As palavras da linha dentro da extensão da barra e logo acima dela, contíguas: (primeira palavra, última
palavra, retângulo, spans) ou ``None``. Os spans do expoente colados ao fim (ainda acima da barra) entram.
~~~~

*comentário, linha 176*

~~~~text
O expoente ou índice colado no fim (mais alto, ou mais baixo, que a faixa da barra) é do numerador.
~~~~

*comentário no fim da linha, linha 181*

~~~~text
há uma palavra de fora (ou fora da altura) no meio: não é uma peça só
~~~~

### `_sentence_continues`

*docstring, linha 191*

~~~~text
Depois do denominador, a linha segue com o texto corrido ("... angular −1/2, que passa por (4, 1);"): os spans
seguintes têm o corpo da frase, maior que o do denominador (``FRACTION_BAR_SENTENCE_RATIO``). O numerador da
fração seguinte (``p + y``) tem o tamanho do denominador, e continua sem ser separado com segurança.
~~~~

### `_denominator`

*docstring, linha 202*

~~~~text
O mesmo para a linha de baixo: as palavras dentro da extensão da barra e logo abaixo dela; a linha é só
elas e, no fim, pontuação de fechamento. ``(texto, spans, retângulo, quantos spans do começo são dele)``.
~~~~

*comentário no fim da linha, linha 209*

~~~~text
a linha começa por outra coisa, ou tem uma palavra de fora no meio
~~~~

*comentário, linha 213*

~~~~text
O alto do denominador fica logo abaixo da barra; um expoente dele pode subir um pouco mais.
~~~~

*comentário no fim da linha, linha 219*

~~~~text
o que vem depois do denominador não é só pontuação de fechamento nem a frase que continua
~~~~

*comentário no fim da linha, linha 222*

~~~~text
"2." é o marcador de um item, não um denominador (o ponto depois dele é pontuação só com o espaço)
~~~~

### `_useful`

*comentário no fim da linha, linha 234*

~~~~text
uma palavra ("Final", o cabeçalho de uma coluna) não é peça de fração
~~~~

### `bar_fractions`

*docstring, linha 242*

~~~~text
As frações empilhadas da página achadas pela barra (ver o topo do arquivo). ``rules`` são os retângulos dos
desenhos; ``skip``, as linhas que não entram (região em destaque, figura, peça de outra fração).
~~~~

*comentário no fim da linha, linha 266*

~~~~text
sem texto dos dois lados (sublinhado, régua) ou ambíguo
~~~~

*comentário no fim da linha, linha 276*

~~~~text
a pontuação do fim da fração cairia no meio do resto da linha do numerador
~~~~

### `_slice`

*docstring, linha 301*

~~~~text
Os spans do numerador, o primeiro cortado no começo da primeira palavra e o último no fim da última.
~~~~

## `extraction/pdf_fractions.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Frações empilhadas em fonte comum: só geometria, sem PyMuPDF.

Uma fração digitada num editor de texto (as alternativas ``4/10``, ``4/9``, ``44/100`` de uma lista de
revisão) chega do PDF como **duas** peças de texto, uma sobre a outra, em fonte comum — não em fonte de
matemática, que ``pdf_regions`` já trata. O numerador é o fim da linha da alternativa (``a) 4``) ou uma
linha curta sozinha; o denominador é outra linha curta, logo abaixo e menor, num bloco à parte. Extraído
como texto, saía "a) 4" e, num parágrafo separado, "10": o sentido some.

A regra é geométrica e **independe da fonte**:

- o denominador é uma linha **curta** (até ``FRACTION_MAX_CHARS`` caracteres, de dígitos, letras e sinais,
  sem pontuação final: "81." é marcador, não denominador);
- o numerador é uma palavra curta (do mesmo tipo) de uma linha acima dele, e **não maior**: o denominador
  não é mais alto que a linha do numerador;
- os dois são **centralizados** um sobre o outro (os centros diferem no máximo ``FRACTION_ALIGNMENT`` da maior
  largura, o que já exige que se sobreponham): os itens de uma lista se alinham à esquerda e não são
  numerador e denominador;
- o centro do denominador está **mais abaixo** que o do numerador, de ``FRACTION_MIN_SHIFT`` a
  ``FRACTION_MAX_SHIFT`` da altura da linha — duas linhas de texto seguidas ficam bem mais longe que isso —, ou
  até ``FRACTION_MAX_SHIFT_BAR`` se há uma **barra** (um traço horizontal curto) entre os dois;
- não há uma terceira peça curta empilhada embaixo do denominador (uma lista de números, e não uma fração).

Duas variações do mesmo desenho (a energia ``kx²/2`` de uma lista de MHS):

- o numerador pode ter um **expoente** colado, em fonte menor e mais alta: ``kx`` + ``2`` é o numerador ``kx²``
  (o expoente não é uma peça à parte, nem fica de fora da região);
- o PyMuPDF põe, na linha do denominador, a pontuação de fechamento que vem logo depois da fração (``2`` e o
  ``).`` do "(…kx²/2)." são **uma linha**, "2 )."): o denominador é o começo da linha, e o resto, só de
  pontuação de fechamento, volta ao fluxo depois da fração. Isso só vale se o numerador é o fim da linha dele
  (a pontuação cairia no meio do resto da linha) e a linha do denominador não começa por um marcador.

Três exclusões (falsos positivos de uma auditoria visual dos recortes):

- uma peça que é **uma palavra** de três letras ou mais ("LIVRO" sob o "7" do logotipo, "Final" sobre o "48" do
  cabeçalho de uma tabela, "desde") não é numerador nem denominador de fração;
- sem barra, as duas peças precisam ter **algum dígito**: "a" sobre "de", duas palavras de um texto estreito, uma
  sobre a outra, não são fração;
- sem barra, um numerador que vem logo depois de um **parêntese de abertura** ("(︁5" sobre "1", o número
  binomial) não é fração: o binomial não tem barra.

Os marcadores de exercício e de alternativa, os números de página (que já saíram do texto) e o texto de uma
região já recortada ficam de fora.
~~~~

*comentário no fim da linha, linha 58*

~~~~text
do centro do denominador abaixo do numerador, em alturas da linha do numerador
~~~~

*comentário no fim da linha, linha 61*

~~~~text
a barra não é muito mais larga que a maior das duas peças
~~~~

*comentário no fim da linha, linha 66*

~~~~text
a fonte de símbolos põe um deles depois do "(" grande
~~~~

*comentário, linha 68*

~~~~text
Letras gregas (λ, π…) e as do alfabeto matemático (𝜆, 𝜋…) também são peças: "η·λ / 2".
~~~~

*comentário no fim da linha, linha 70*

~~~~text
a pontuação de fechamento que o PyMuPDF põe na linha do denominador
~~~~

### `StackedFraction`

*docstring, linha 75*

~~~~text
Numerador (a palavra ``chars`` do span ``span`` da linha ``numerator_line``) e denominador (a linha
inteira ``denominator_line``) de uma fração empilhada em fonte comum.
~~~~

*comentário, linha 87*

~~~~text
O último span do numerador: depois do ``span`` vêm os do expoente (``end_span > span``). E quantos spans do
começo da linha do denominador são dele (o resto é pontuação de fechamento, que volta ao fluxo).
~~~~

*comentário, linha 91*

~~~~text
Só a fração achada pela barra (``pdf_fraction_bars``): o numerador pode ter vários spans, e o último termina em
``last_end`` (o resto dele fica no fluxo); ``pieces`` são os spans das duas peças, para ver se resolveram bem.
~~~~

### `_after_opening_parenthesis`

*docstring, linha 106*

~~~~text
O que vem logo antes da palavra, na linha, é um parêntese de abertura (o "(" grande do binomial, com ou sem o
seletor de variação que a fonte de símbolos lhe põe).
~~~~

### `_marker_end`

*docstring, linha 114*

~~~~text
Onde termina o marcador de exercício ou de alternativa no começo da linha ("Questão 1", "1.", "a)"), no
texto da linha; 0 se a linha não começa por um. O número de um marcador não é numerador.
~~~~

### `_script_run`

*docstring, linha 131*

~~~~text
Os spans de expoente ou de índice colados ao fim do span ``index``: (último span, o expoente ou índice em
Unicode, o retângulo deles), ou ``None`` se não há. Um expoente (ou índice) é menor que a base (até
``SCRIPT_SIZE_RATIO``), tem o pé mais alto (mais baixo) por ``SCRIPT_MIN_SHIFT`` e cola nela
(``SCRIPT_MAX_GAP``), e só tem caracteres que o Unicode escreve em sobrescrito (dígitos, sinal, n, i) ou
subscrito (esses e j). Um trecho assim que não cabe (o "◦" de "110◦", um expoente longo) tira a palavra de
numerador (``_NOT_A_NUMERATOR``): o numerador não é só a base, e fundi-la deixaria o resto para trás.
~~~~

*comentário, linha 149*

~~~~text
Positivo: mais alto. Pela linha de base, se o PDF a dá; senão, pelo pé do retângulo.
~~~~

### `_words`

*docstring, linha 169*

~~~~text
As palavras da linha: (span, início, fim, texto, retângulo estimado pela proporção de caracteres
do span, último span, expoente). O expoente colado à última palavra de um span (``kx`` + ``2``) é parte
dela: o retângulo o inclui e os spans dele não são palavras à parte.
~~~~

### `_scripted`

*docstring, linha 200*

~~~~text
O texto do denominador, com o índice ou expoente que ele tem em Unicode ("D" + "1" -> "D₁"): a base é o
primeiro span e o resto dos ``count`` spans é o índice. Sem isso, ``text`` como veio.
~~~~

### `_denominator_core`

*docstring, linha 211*

~~~~text
O denominador de uma linha: (texto, retângulo, spans do começo que são dele). A linha toda, se ela é uma
peça; ou, se o resto é só pontuação de fechamento (")."), o começo dela. ``None`` se não é peça.
~~~~

*comentário no fim da linha, linha 218*

~~~~text
"2)." é marcador de alternativa, não denominador com pontuação
~~~~

### `_ends_the_line`

*docstring, linha 233*

~~~~text
A palavra (com o expoente) é o fim da linha: não sobra texto depois dela.
~~~~

### `_bar_between`

*docstring, linha 241*

~~~~text
Um traço horizontal curto entre os centros das duas peças, cobrindo ao menos metade da menor.
~~~~

### `_pairs`

*comentário no fim da linha, linha 271*

~~~~text
o denominador não é maior que a linha do numerador
~~~~

*comentário no fim da linha, linha 277*

~~~~text
a pontuação do fim da fração cairia no meio do resto da linha do numerador
~~~~

*comentário no fim da linha, linha 279*

~~~~text
a palavra faz parte do marcador da linha: "Questão 1" não tem numerador
~~~~

*comentário no fim da linha, linha 290*

~~~~text
duas palavras de um texto estreito, ou o número binomial: não são fração
~~~~

*comentário no fim da linha, linha 295*

~~~~text
mais de uma candidata: ambígua, nada é fundido
~~~~

### `stacked_fractions`

*docstring, linha 304*

~~~~text
As frações empilhadas em fonte comum da página. ``rules`` são os retângulos dos desenhos (as barras
de fração são os traços finos); ``skip``, as linhas que não entram (já numa região, ou retiradas).
~~~~

*comentário no fim da linha, linha 314*

~~~~text
o mesmo numerador para dois denominadores: ambíguo
~~~~

*comentário no fim da linha, linha 316*

~~~~text
uma pilha de três peças (uma lista de números): não é fração
~~~~

## `extraction/pdf_order.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
A ordem de leitura dos blocos de uma página.

O PyMuPDF entrega os blocos na ordem em que o PDF os **desenha**, e um PDF de diagramação (InDesign) não desenha de cima
para baixo: no PDF de validação do 6º ano do SAS, a barra "Língua Portuguesa – Questões de 01 a 10" (acima da questão 1) é
desenhada depois das alternativas dela, a foto da questão 1 depois do texto abaixo dela, e na página 4 a questão 6 (embaixo)
vem antes da 5 (em cima). O fluxo seguia essa ordem, e o título aparecia depois da questão.

Regra (``reading_order``): um bloco, de texto ou de imagem, que está **inteiro acima** de outro e se **sobrepõe a ele na
horizontal** (ao menos metade do mais estreito) vem antes dele. Essa relação "acima de" é geométrica e não tem ciclo; a ordem
é uma ordenação topológica dela, e **o desempate é a ordem de desenho**: entre os blocos que podem vir agora, vem o desenhado
primeiro. Então uma página já em ordem de leitura não muda, e blocos que não se empilham (colunas lado a lado, uma figura ao
lado do texto) ficam como o PDF os desenhou. Nada é retirado nem alterado: só a ordem da lista.

Duas alternativas foram descartadas com PDFs reais: (1) pôr cada bloco antes do primeiro desenhado abaixo dele, e (2) trazer
para antes de um bloco só os que o precedem, mantendo o resto na ordem de desenho. No PDF de slides de física
(``aquecimento-física``), o número da página, desenhado no começo e embaixo, puxava o corpo para antes dos títulos; e no 6º
ano do SAS, uma ordenação que só olhava os pares desenhados na ordem errada deixava as alternativas de uma questão passarem à
frente do enunciado que esperava a foto de cima.

Uma página com mais de ``MAX_BLOCKS`` blocos (uma tabela densa) não é reordenada: a comparação par a par custaria mais do
que a página pede, e uma tabela já vem em ordem de linha.
~~~~

*comentário no fim da linha, linha 28*

~~~~text
fração da largura do bloco mais estreito que precisa se sobrepor
~~~~

*comentário no fim da linha, linha 29*

~~~~text
pt: o fim do bloco de cima pode passar um pouco do começo do de baixo
~~~~

### `_above`

*docstring, linha 34*

~~~~text
``upper`` está inteiro acima de ``lower`` (com ``TOLERANCE``) e os dois se sobrepõem na horizontal.
~~~~

### `reading_order`

*docstring, linha 44*

~~~~text
Os mesmos blocos na ordem de leitura (ver o topo do módulo); a lista de entrada não é alterada.
~~~~

*comentário no fim da linha, linha 50*

~~~~text
quantos blocos ainda precisam vir antes deste
~~~~

*comentário no fim da linha, linha 55*

~~~~text
os dois "acima" um do outro (blocos de altura quase nula) não dizem nada
~~~~

*comentário no fim da linha, linha 64*

~~~~text
um ciclo (só com blocos de altura quase nula): quebra no primeiro por desenho
~~~~

## `extraction/pdf_orphans.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Linhas órfãs de um PDF: só geometria, sem PyMuPDF.

Uma linha **curta** (até ``ORPHAN_MAX_CHARS`` caracteres: dígitos, letras, sinal) que fica logo abaixo de outra
linha, **embaixo do texto dela** e não na margem, num bloco à parte, quase sempre é parte de uma fração (o
denominador) ou de um expoente ou índice que a leitura não juntou ao texto. Se virar um parágrafo próprio, o
sentido se perde em silêncio: o Word mostra "kx2" numa linha e "2" noutra.

A regra aponta, não conserta: o que é fração tem o detector próprio (``pdf_fractions``); o resto fica sinalizado
no exercício, com confiança média. Uma linha de marcador de exercício ou de alternativa não é órfã, nem a que
fica na margem da linha de cima (o item de uma lista, o fim de um parágrafo), nem a de um bloco que é o mesmo da
linha de cima (o reflow a junta).
~~~~

*comentário no fim da linha, linha 21*

~~~~text
caracteres visíveis da linha, contando a pontuação de fechamento que o PyMuPDF põe nela
~~~~

*comentário no fim da linha, linha 22*

~~~~text
do centro da órfã abaixo do centro da linha de cima, em alturas da órfã
~~~~

*comentário no fim da linha, linha 23*

~~~~text
em alturas da maior das duas: mais longe que isso é outra linha de texto
~~~~

*comentário no fim da linha, linha 24*

~~~~text
a órfã começa ao menos isto (em alturas) à direita do começo da linha de cima
~~~~

*comentário no fim da linha, linha 25*

~~~~text
e não passa do fim dela por mais que isto (em alturas)
~~~~

*comentário no fim da linha, linha 26*

~~~~text
uma linha ao lado, na mesma altura, a menos disto (em alturas): a órfã é parte de uma fileira
~~~~

*comentário no fim da linha, linha 28*

~~~~text
"a)" sozinho: o rótulo de uma alternativa cujo texto veio em outro trecho
~~~~

### `_has_row_neighbour`

*docstring, linha 39*

~~~~text
Há uma linha **ao lado** da órfã, na mesma altura e sem se sobrepor a ela em x (a palavra "e" que a fórmula
inline do meio da frase partiu em linha própria tem o resto da frase dos dois lados). Uma linha de cima que a
cobre (a fração) não é vizinha: ela se sobrepõe em x.
~~~~

*comentário no fim da linha, linha 53*

~~~~text
cobre a órfã em x: está em cima dela, não ao lado
~~~~

### `orphan_lines`

*docstring, linha 60*

~~~~text
As linhas órfãs da página, cada uma com a linha de cima a que parece pertencer: ``(órfã, de_cima)``.
``skip`` são as linhas que já têm destino (uma região, uma fração): não são órfãs, mas continuam sendo a linha
de cima de outra.
~~~~

*comentário no fim da linha, linha 65*

~~~~text
a linha de cima e a vizinha de fileira podem ser de qualquer destino
~~~~

*comentário, linha 66*

~~~~text
Um bloco com texto de verdade (mais que uma peça curta) é um parágrafo: a linha curta dele se junta ao resto.
Só o bloco inteiro de peças curtas vira parágrafo próprio.
~~~~

*comentário no fim da linha, linha 90*

~~~~text
na margem da linha de cima, ou fora do texto dela
~~~~

## `extraction/pdf_page_elements.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Elementos repetidos de página: cabeçalho, rodapé, número de página e
imagem decorativa.

Um PDF repete, em toda página, coisas que não fazem parte de nenhum
exercício — o nome do autor no rodapé, o número da página, a barra
gráfica do cabeçalho. Sem tratamento, elas entram no fluxo normal: o
rodapé de uma página cola no fim do enunciado que termina nela, e a barra
decorativa vira uma "imagem do exercício". Medido nos PDFs reais de
validação: em C6E1, 195 ocorrências de imagem decorativa caíam dentro de
exercícios, e 65 linhas de rodapé dentro de enunciados.

Esta etapa só **decide** o que é repetido; quem retira e registra é
``extraction/pdf.py``. Nada é retirado em silêncio: o que sai do texto vai
para ``RichRawDocument.discarded``.

Critérios — todos precisam valer, e na dúvida o elemento fica:

- **faixa de margem**: a ocorrência está inteira na faixa de cima ou na
  de baixo da página — 12% de cada borda para texto, 15% para imagem. Nas
  apostilas LaTeX de validação, um filete decorativo logo abaixo do título
  do slide fica entre 12,3% e 13,2% da altura; medido nos 16 PDFs de
  validação, subir a faixa de imagem para 15% não retira mais nada além
  desse filete. O texto fica em 12%: a faixa de 12% a 15% tem conteúdo
  (enunciados e alternativas, em documentos próprios de validação);
- **imagem**: os mesmos bytes (imagem e máscara), na mesma faixa, em 3 ou
  mais páginas;
- **texto**: a linha normalizada (cada número vira ``#``, espaços
  colapsados — "1 / 52" e "2 / 52" são a mesma linha) aparece, na mesma
  faixa, em pelo menos metade das páginas **e** em pelo menos 3 páginas
  (num documento de 1 ou 2 páginas, "metade" seria uma página só, e o
  título viraria cabeçalho);
- **número de página**: uma linha só de dígitos só se agrupa com outras
  se ``número − índice da página`` for o mesmo — é o que um número de
  página faz, avançar junto com a página. Um número de seção sozinho no
  alto da página ("2" acima de "Isomeria geométrica", "3" acima de
  "Isomeria óptica" duas páginas depois) ou um dígito solto de conteúdo
  perto da borda (o "3" de uma resposta, na página 10) tem outra
  diferença e fica no seu próprio grupo, pequeno demais para ser retirado;
- **nunca um marcador**: uma linha que começa como exercício ou
  alternativa (``exercise_formatter.patterns``) nunca é retirada. A
  normalização deixa "Questão 12" e "Questão 13" iguais, e um documento
  com o número da questão no alto de cada página perderia todos os
  exercícios — a mesma garantia de zero perda de marcador da remontagem
  de parágrafo.

A faixa é medida por ocorrência e o agrupamento é por faixa: a mesma
imagem no meio de uma página (uma figura de conteúdo que se repete) nunca
é retirada, nem conta para o mínimo de páginas; o mesmo texto no meio de
uma página (o nome do autor na capa) também fica.
~~~~

### `PageText`

*docstring, linha 68*

~~~~text
Uma linha de texto, com a posição vertical como fração da altura da
página (0 = topo, 1 = base).
~~~~

### `PageImage`

*docstring, linha 79*

~~~~text
Uma ocorrência de imagem; ``source`` identifica os bytes.
~~~~

### `is_page_number`

*docstring, linha 100*

~~~~text
Só dígitos decimais (``isdecimal``, não ``isdigit``: um "²" passaria
em ``isdigit`` e quebraria o ``int``).
~~~~

### `_repeated`

*docstring, linha 111*

~~~~text
Os índices cujo grupo (chave não nula) aparece em páginas suficientes.
~~~~

### `repeated_texts`

*docstring, linha 121*

~~~~text
Índices, em ``lines``, das linhas a retirar.
~~~~

### `repeated_images`

*docstring, linha 141*

~~~~text
Índices, em ``images``, das ocorrências a retirar.
~~~~

## `extraction/pdf_reflow.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Remontagem de parágrafo: linhas físicas de PDF -> ``RawParagraph``.

Um PDF não tem parágrafo: tem **linhas** (uma por quebra visual), que
``extraction/pdf.py`` lê de cada bloco de texto, na ordem nativa do
PyMuPDF. Juntar essas linhas de volta em parágrafos é uma etapa própria,
nomeada e testável sozinha — diferente de TXT e DOCX, que já chegam como
parágrafo/linha e nunca precisaram disso.

Regra: uma linha só termina o parágrafo atual se (a) ela termina em
pontuação final, ou (b) a próxima linha bate com um padrão de início de
exercício ou de alternativa (``exercise_formatter.patterns``). Sem a
condição (b), um enunciado sem pontuação final na última linha ("Qual é a
capital do Brasil") coladas às alternativas, ou alternativas digitadas
coladas umas às outras sem linha em branco entre elas, se fundiriam numa
única linha de texto — e o rótulo de uma alternativa no meio dela não é
reconhecido pelo parser, que só vê marcadores no **início** de uma linha.
Isso mediu 29–57% de marcadores perdidos nos documentos da investigação
que precedeu esta versão; com a condição (b), zero.

Zero perda de marcador é o mesmo padrão que os outros extratores já
garantem (ver README): a remontagem nunca pode ser a causa de um
exercício ou alternativa desaparecer.
~~~~

*comentário, linha 33*

~~~~text
Pontuação que termina uma frase ou uma cláusula — inclusive ":", comum antes
de uma lista de alternativas ("Sabendo que:"), onde também é correto
encerrar o parágrafo.
~~~~

### `PdfSpan`

*docstring, linha 41*

~~~~text
Um trecho contíguo de texto de uma linha, com a mesma formatação —
o equivalente, para PDF, de um ``RawRun`` antes de ganhar posição no
parágrafo final.

``is_math_font`` diz que a fonte do span é uma fonte de matemática
conhecida (ver ``extraction/pdf.py``); vira ``RawRun.is_math_font``
depois da junção, para o parser sinalizar e rebaixar a confiança.
``unmapped_offsets`` vira ``RawRun.unmapped_offsets``, do mesmo jeito.
~~~~

*comentário no fim da linha, linha 55*

~~~~text
vira ``RawRun.region`` (fórmula inline recortada)
~~~~

*comentário, linha 56*

~~~~text
A linha só de número que parece marcador de exercício, mas é parte de uma
fração (``pdf_regions.formula_fragment_lines``): vira ``RawRun.formula_fragment``.
~~~~

*comentário, linha 59*

~~~~text
O trecho está dentro de um desenho vetorial que não virou figura: vira ``RawRun.figure_text``.
~~~~

*comentário, linha 61*

~~~~text
O texto que a reconstrução de uma fração acrescenta ("/", "(", ")"): vira ``RawRun.generated``.
~~~~

*comentário, linha 63*

~~~~text
A linha curta abaixo da linha de cima (``pdf_orphans``): vira ``RawRun.orphan_line``.
~~~~

*comentário, linha 65*

~~~~text
Sobrescrito/subscrito deduzido da geometria (``extraction/pdf_scripts.py``): vira
``RawRun.vertical_align`` e ``RawRun.vertical_from_geometry``.
~~~~

*comentário, linha 68*

~~~~text
O que a tabela de fonte restaurou neste trecho (``RawRun.restored``).
~~~~

### `PdfLine`

*docstring, linha 74*

~~~~text
Uma linha física, como o PyMuPDF a devolve: uma sequência de spans.
~~~~

*comentário, linha 77*

~~~~text
O ":" no fim desta linha é de uma frase que continua na linha de baixo (a linha seguinte é do mesmo bloco, do mesmo
tamanho de fonte e do mesmo recuo, e esta linha chega à borda direita do texto): ele não encerra o parágrafo
(``pdf_units.soft_colon_lines``).
~~~~

*comentário, linha 81*

~~~~text
A quebra depois desta linha é do texto (um verso de poema, ``pdf_verse``): vira quebra de linha no mesmo parágrafo, e
o parágrafo não termina na pontuação final do verso.
~~~~

*comentário, linha 84*

~~~~text
O parágrafo termina nesta linha (a primeira de um bloco que abre com um título em negrito: "RESOLUÇÕES" e a nota que vem sob ele).
~~~~

### `_starts_marker`

*docstring, linha 93*

~~~~text
A linha bate com um padrão de início de exercício ou de alternativa.
~~~~

### `_ends_paragraph`

*comentário no fim da linha, linha 106*

~~~~text
o verso não encerra o parágrafo; só um item novo ("a)", "1.")
~~~~

### `_join`

*docstring, linha 114*

~~~~text
Junta as linhas de um parágrafo, inserindo um espaço entre uma linha
e a próxima (a quebra visual do PDF não é um espaço no texto) — ou uma
quebra de linha, se a de cima é um verso (``PdfLine.hard_break``).
~~~~

*comentário no fim da linha, linha 124*

~~~~text
(o PyMuPDF já deixa o "\n" no fim de alguns versos)
~~~~

*comentário no fim da linha, linha 126*

~~~~text
dentro do texto do verso: no Word é uma quebra de linha (w:br)
~~~~

*comentário no fim da linha, linha 128*

~~~~text
(um "\n" avulso seria, no Word, um parágrafo novo)
~~~~

### `reflow_lines`

*docstring, linha 152*

~~~~text
Remonta uma sequência de linhas físicas em parágrafos.

Pensada para operar dentro de um **bloco** do PyMuPDF (que já
corresponde a um parágrafo no caso comum): o resultado normalmente é
um só ``RawParagraph``, e mais de um só quando o bloco junta, na
mesma caixa de texto, mais de um parágrafo lógico (o caso típico:
alternativas digitadas sem linha em branco entre elas).
~~~~

## `extraction/pdf_regions.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Regiões de fórmula numa página de PDF: só geometria, sem PyMuPDF.

Um PDF não tem "fórmula": tem trechos de texto em fonte de matemática
espalhados na página. O PyMuPDF entrega uma fração como linhas separadas —
o numerador, o traço (um desenho), o denominador —, e um somatório, uma raiz
ou um expoente do mesmo jeito; extraído como texto, sai "an+1", "n + 1" numa
linha e "n" na outra. Este módulo agrupa essas peças em **regiões**, para a
extração recortar a imagem da região do PDF original (ver ``extraction/pdf.py``).

A unidade é a **fileira**: as linhas do PyMuPDF que se sobrepõem na vertical
(ao menos ``ROW_OVERLAP`` da altura da menor) e estão perto na horizontal
(até ``ROW_GAP``) formam uma linha visual — com as peças empilhadas de uma
fração dentro dela. Medido num roteiro LaTeX real: numerador e denominador
sobrepõem a linha deles em 25% a 40% da altura; duas linhas de texto
seguidas, no máximo 13%. Uma fileira só de matemática, estreita e colada a
outra fileira de matemática que a cobre na horizontal (os limites de um
somatório, abaixo dele), é peça dessa outra.

Cada fileira com matemática vira, no máximo, uma região:

- **display** — a fileira é dominada por matemática: sem prosa, ou com ao
  menos ``DISPLAY_MATH_RATIO`` dos caracteres em fonte de matemática. O
  recorte **substitui** o texto na exibição (o texto fica na região).
  Fileiras display seguidas (um bloco de equações alinhadas) viram uma
  região só.
- **inline** — matemática no meio de prosa, com peças empilhadas ou com ao
  menos ``INLINE_MIN_MATH`` caracteres de matemática. O texto **fica** no
  fluxo; o recorte da linha inteira é guardado para quem quiser exibi-la
  como imagem. Uma linha de prosa com um "n" solto não vira região.

Um marcador de exercício ou de alternativa ("Exercício 10.", "a)") no início
de uma fileira fica **fora** da região — do texto e do recorte: sem ele, numa
fórmula em destaque, o parser perderia o exercício; e a saída escreve o
número e o rótulo dela, que a imagem não pode repetir. Quando o marcador
divide um span ("2. Se x ="), o corte do recorte é estimado pela proporção
de caracteres do span.

Os traços finos (barra de fração, traço da raiz) que cruzam a região entram
no retângulo dela e ficam marcados como usados — não são figura.
~~~~

*comentário, linha 53*

~~~~text
Uma fileira recuada (``INDENT`` pt além da margem do texto) e isolada (vão
de ``ISOLATION`` da altura dela em cima e embaixo) é display com metade dos
caracteres em matemática: uma equação em destaque com "e", "para todo".
~~~~

*comentário no fim da linha, linha 60*

~~~~text
deslocamento vertical (fração da altura) que conta como peça empilhada
~~~~

*comentário no fim da linha, linha 61*

~~~~text
largura máxima de uma fileira-satélite, relativa à fileira que a cobre
~~~~

*comentário no fim da linha, linha 62*

~~~~text
pt: espessura máxima de um traço (barra de fração, traço de raiz)
~~~~

*comentário no fim da linha, linha 63*

~~~~text
pt: até onde, em volta da fórmula, um traço ainda é da caixa dela
~~~~

*comentário no fim da linha, linha 150*

~~~~text
pt: o quanto a moldura passa da fórmula e ainda é "a moldura dela"
~~~~

*comentário, linha 254*

~~~~text
"9.1 a) x = 8 ...": o rótulo capítulo.item de uma lista (Matemática Básica) também fica como texto na frente da fórmula em destaque
da fileira, e não dentro da imagem (o leitor o reconhece como marcador pela sequência, ver ``parsing/exercise_segmenter.py``).
~~~~

*comentário, linha 357*

~~~~text
--- linhas que parecem marcador mas são parte de uma fração ---------------------------
~~~~

*comentário no fim da linha, linha 360*

~~~~text
deslocamento vertical (fração da altura) que separa numerador de denominador
~~~~

*comentário no fim da linha, linha 361*

~~~~text
vão máximo entre as peças empilhadas (fração da altura)
~~~~

*comentário no fim da linha, linha 362*

~~~~text
a outra peça da fração tem largura comparável (até 3x a do número, mais PARTNER_SLACK)
~~~~

*comentário no fim da linha, linha 364*

~~~~text
numerador e denominador são centralizados: os centros diferem no máximo isso da largura maior
~~~~

*comentário no fim da linha, linha 365*

~~~~text
a barra de fração acompanha o número: não é muito mais larga que ele
~~~~

*comentário no fim da linha, linha 367*

~~~~text
pt entre o fim do sinal de raiz e o radicando
~~~~

*comentário, linha 527*

~~~~text
--- figuras vetoriais --------------------------------------------------------------
~~~~

*comentário, linha 529*

~~~~text
Um desenho vetorial (TikZ, uma figura do Word) não é imagem no PDF: são
traços e preenchimentos (``page.get_drawings()``), e a extração de texto só
vê os rótulos dele, soltos como parágrafos ("r1", "P", "(i)"). Os desenhos
são agrupados por proximidade em figuras, e cada figura é recortada da
página com os rótulos que estão dentro dela ou colados a ela.
~~~~

*comentário, linha 535*

~~~~text
Não são figura: o que a fórmula já usou (barra de fração), o que está na
faixa de margem da página (o filete do cabeçalho e do rodapé, já tratados
como elementos repetidos), as **molduras** (uma forma fechada com texto
dentro e nenhum outro desenho — a caixa de um título) e os traços
pequenos ou isolados (um sublinhado).
~~~~

*comentário no fim da linha, linha 542*

~~~~text
pt entre figuras lado a lado (os três triângulos de palitos)
~~~~

*comentário no fim da linha, linha 543*

~~~~text
pt entre figuras empilhadas (as fileiras do Conjunto de Cantor, com os números entre elas)
~~~~

*comentário no fim da linha, linha 544*

~~~~text
pt: com o lado maior menor que isso, é um ícone ou um ponto (um quadrado de 15,6 pt de uma figura passa)
~~~~

*comentário no fim da linha, linha 545*

~~~~text
um desenho que cobre metade da página é fundo (de slide)
~~~~

*comentário no fim da linha, linha 546*

~~~~text
uma moldura pode ter um ícone, um filete: menos que isso da área dela
~~~~

*comentário no fim da linha, linha 547*

~~~~text
caracteres de prosa: mais que isso dentro, é caixa de texto
~~~~

*comentário, linha 548*

~~~~text
Um filete que atravessa a página (90% da largura, até 6 pt de altura) é
enfeite: a barra sob o título de um slide, colada à figura logo abaixo.
Uma moldura pequena (um nó numerado de um diagrama: um círculo com "2"
dentro) encostada numa figura é parte dela, e não uma caixa de texto.
~~~~

*comentário no fim da linha, linha 555*

~~~~text
um rótulo é curto: "r1", "C2", "(iii)", "1/3"
~~~~

*comentário no fim da linha, linha 556*

~~~~text
pt da borda da figura até um rótulo de fora
~~~~

*comentário, linha 557*

~~~~text
Um rótulo ao lado da figura pode ser mais comprido que um rótulo curto ("hoje: juntas, 30 anos"): até
``SIDE_LABEL_MAX_CHARS`` caracteres, na altura da figura, colado a ela, sem ser pedaço de uma frase.
~~~~

*comentário no fim da linha, linha 560*

~~~~text
a mesma faixa de margem dos elementos repetidos de página
~~~~

*comentário, linha 561*

~~~~text
Uma forma preenchida com texto dentro (a lousa, a etiqueta, o mostrador) é parte da figura, e não uma
moldura, quando é compacta: área mínima (o número num círculo, o selo, ficam de fora), máximo de
proporção (a barra de título e a faixa comprida ficam de fora) e fração máxima da página. Mais que
``FRAME_FIGURE_MAX_PIECES`` formas assim num mesmo grupo é uma tabela de células, e não uma figura.
~~~~

*comentário, linha 569*

~~~~text
Uma etiqueta, um rótulo, um mostrador tem uma palavra de texto no máximo (de três letras ou mais): uma caixa
com duas ou mais é um quadro de texto (o "Sem pressa / Cada bloco depende do anterior" de uma apostila).
~~~~

*comentário no fim da linha, linha 572*

~~~~text
uma barra comprida: 8 para 1 ou mais (a mesma proporção de ``_bar``)
~~~~

*comentário no fim da linha, linha 573*

~~~~text
linhas de texto dentro de um desenho rejeitado para o texto virar suspeito
~~~~

*comentário, linha 574*

~~~~text
Uma figura que cabe em 30 x 20 pt (largura e altura, nesta ou na outra ordem) é um rótulo com a seta dele ou uma caixa de
resposta, e não um desenho. Nas 124 figuras dos 16 PDFs de validação, as de verdade têm 47 pt ou mais no lado menor (um
tabuleiro 3 x 3 de 47 x 47 pt é a menor), e uma molécula de 37 x 27 pt de um fixture de teste passa; as que cabem em
30 x 20 eram 2 setas e o rótulo "sim" de um fluxograma (28 x 7, 24 x 15) e uma caixa de resposta (22 x 17). Uma reta
numérica fina e comprida (100 x 10) tem área pequena e passa: o limite é por lado, e não a área.
~~~~

*comentário, linha 581*

~~~~text
Um fluxograma: caixas (molduras e formas com texto) ligadas por setas e linhas.
~~~~

*comentário no fim da linha, linha 582*

~~~~text
pt: o traço ou a ponta de seta encosta na caixa a menos disto
~~~~

*comentário no fim da linha, linha 583*

~~~~text
pt: o traço de uma seta; a régua de uma tabela é mais longa
~~~~

*comentário no fim da linha, linha 585*

~~~~text
caracteres de texto dentro das caixas de um fluxograma (o limite de ``FIGURE_MAX_PROSE`` é de figura comum)
~~~~

*comentário no fim da linha, linha 586*

~~~~text
da altura da página: uma união maior que isso fica separada ("figura grande")
~~~~

*comentário no fim da linha, linha 758*

~~~~text
pt: os cantos de uma moldura de quatro traços se encontram a menos disto
~~~~

*comentário no fim da linha, linha 760*

~~~~text
pt: o texto de cima e o de baixo de uma barra de fração estão a até isto dela
~~~~

*comentário no fim da linha, linha 863*

~~~~text
pt: um desenho da faixa de margem só se junta à caixa de resposta se encostar nela
~~~~

*comentário, linha 1095*

~~~~text
--- colunas da página -----------------------------------------------------------------------
~~~~

*comentário, linha 1097*

~~~~text
Numa página de duas colunas, a ordem nativa do PyMuPDF lê a coluna da esquerda inteira e depois a da
direita. Uma figura da coluna da direita não pode ser posta "antes da primeira linha abaixo dela" nessa
ordem: a primeira linha abaixo dela, na ordem nativa, é da coluna da esquerda. As colunas saem da
distribuição das linhas de texto da página (a margem esquerda de cada uma), e a figura pertence à
coluna em que está.
~~~~

*comentário no fim da linha, linha 1103*

~~~~text
linhas de corpo com a mesma margem esquerda para formar uma coluna
~~~~

*comentário no fim da linha, linha 1104*

~~~~text
uma linha de corpo tem texto de verdade (e não um rótulo, um número)
~~~~

*comentário no fim da linha, linha 1105*

~~~~text
pt entre as margens esquerdas de uma mesma coluna
~~~~

*comentário no fim da linha, linha 1106*

~~~~text
fração da largura da página entre as margens esquerdas de duas colunas
~~~~

*comentário no fim da linha, linha 1107*

~~~~text
fração da largura de uma caixa dentro de uma coluna para ela ser dessa coluna
~~~~

*comentário no fim da linha, linha 1108*

~~~~text
fração da largura da página: uma linha mais larga (um título, um parágrafo de página inteira) não é de coluna
~~~~

### `Span`

*comentário, linha 73*

~~~~text
Uma peça de símbolo extensível (a fonte CMEX do TeX: a soma "X", os radicais, as
chaves e os parênteses grandes), que sai do PDF como a letra do código.
~~~~

*comentário, linha 76*

~~~~text
O que a tabela de fonte restaurou neste trecho (``PdfSpan.restored``).
~~~~

*comentário, linha 78*

~~~~text
A linha de base (o y da origem, que cresce para baixo), quando o PDF a dá: o expoente e o índice se medem por
ela, e não pelo retângulo (cujo pé quase não muda quando o trecho é pequeno e rebaixado).
~~~~

### `Line`

*docstring, linha 85*

~~~~text
Uma linha do PyMuPDF. ``key`` a identifica na página (bloco, linha).
~~~~

### `Marker`

*docstring, linha 106*

~~~~text
Onde termina o marcador no começo de uma linha: os spans antes de
``span`` são dele inteiros, e de ``span`` os ``chars`` primeiros
caracteres.
~~~~

### `Marker.split`

*docstring, linha 115*

~~~~text
O texto do marcador e os spans do resto da linha (o primeiro
cortado, com o retângulo estimado pela proporção de caracteres).
~~~~

### `FormulaRegion`

*docstring, linha 132*

~~~~text
Uma região de fórmula: as linhas (ou, na primeira, os spans depois do
marcador) que ela leva, o retângulo e o modo.
~~~~

*comentário, linha 138*

~~~~text
O marcador que fica fora: a linha, o span em que ele termina e quantos
caracteres desse span são dele (``Marker``).
~~~~

*comentário, linha 142*

~~~~text
A fileira tem peças empilhadas em linhas separadas do PyMuPDF (numerador e
denominador, os limites de um somatório): o texto sai em pedaços.
~~~~

*comentário, linha 145*

~~~~text
Uma moldura em volta da fórmula: ``INCLUDED`` (ela entra no recorte) ou
``NOT_SIMPLE`` (cerca mais que a fórmula: só o aviso).
~~~~

### `rows`

*docstring, linha 181*

~~~~text
As fileiras da página (componentes conexos de ``_same_row``), cada uma
com as linhas na ordem original.
~~~~

### `_attach_satellites`

*docstring, linha 211*

~~~~text
Junta à fileira de matemática que a cobre uma fileira estreita só de
matemática, colada a ela em cima ou embaixo (limites de somatório).
~~~~

### `_stacked`

*docstring, linha 242*

~~~~text
A fileira tem peças empilhadas: linhas de matemática cujo centro
vertical foge do centro da linha mais alta (a "linha base").
~~~~

### `leading_marker`

*docstring, linha 260*

~~~~text
O marcador de exercício ou de alternativa no começo da linha (com o
espaço que o segue), ou ``None``.
~~~~

### `_isolated_and_indented`

*docstring, linha 284*

~~~~text
A fileira está recuada em relação à margem do texto da página e tem
espaço livre em cima e embaixo: uma equação em destaque ("x = 1, y = 2
e z = 3, para todo n"), mesmo com um pouco de prosa.
~~~~

### `_first`

*docstring, linha 302*

~~~~text
A linha que abre a fileira: a mais à esquerda entre as da linha base.
~~~~

### `formula_regions`

*docstring, linha 312*

~~~~text
As regiões de fórmula da página. ``rules`` são os retângulos dos
desenhos da página; os traços finos que cruzam uma região entram nela. ``frames``
são as molduras (``Drawing.boxed``) com o índice do desenho: a que cerca só a
fórmula entra no recorte dela; a que cerca mais que isso só é registrada.
~~~~

*comentário no fim da linha, linha 325*

~~~~text
alternativas em grade ("a) ...  b) ...  c) ..." na mesma fileira): são itens, não uma fórmula
~~~~

*comentário, linha 335*

~~~~text
(uma alternativa "f) com θ = 60◦" na segunda coluna de uma grade fica recuada e isolada, e não é equação em destaque)
~~~~

### `_stacked_with`

*docstring, linha 372*

~~~~text
Há outra linha empilhada com ``box``: **centralizada** com ele (numerador e
denominador se centram; os itens de uma lista se alinham à esquerda, e uma linha
ao lado não é empilhada), com o centro vertical deslocado, perto, e de largura
comparável. Uma linha de texto larga, logo acima, não é numerador.
~~~~

### `_bar_near`

*docstring, linha 395*

~~~~text
Um traço fino (barra de fração, ou o traço do radical) cobre ao menos metade da
largura de ``box``, a uma linha de altura dele, em cima ou embaixo, e é **curto**:
acompanha o número, e não é uma régua que separa os exercícios.
~~~~

### `_after_radical`

*docstring, linha 411*

~~~~text
O número é o radicando: a linha que acaba no sinal de raiz termina logo antes
dele (ou o cobre um pouco), na mesma altura.
~~~~

### `_marker_box`

*docstring, linha 425*

~~~~text
O retângulo do marcador no começo da linha: da margem esquerda dela até onde o
resto do texto começa.
~~~~

### `formula_fragment_lines`

*docstring, linha 433*

~~~~text
As linhas que começam com um número que parece o marcador de um exercício
("81.", "100.", "2.") mas é parte de uma fórmula: o denominador (ou o numerador)
de uma fração, ou o radicando de uma raiz — e não o começo de um exercício.

Geometria, e não o texto: a linha começa com um marcador **só de número** (a linha
toda pode ser mais, como "100. Assim, ...": o denominador e a frase que segue na
mesma linha) e uma destas: uma barra de fração (ou o traço de um radical) curta,
junto dele, em cima ou embaixo; ou a linha é **só** o número, está dentro da caixa de
uma região de fórmula e empilhada com outra peça centralizada sobre ela (o
denominador sob o numerador); ou vem logo depois de um sinal de raiz. O rótulo de
uma lista ("25. a) A(1, 1)"), mesmo numa região de fórmula e com uma linha curta
ao lado ou embaixo, fica alinhado à esquerda e com texto depois: continua marcador.
~~~~

### `_merge_display`

*docstring, linha 465*

~~~~text
Fileiras display seguidas, sem marcador entre elas, viram uma região:
um bloco de equações alinhadas é uma fórmula só.
~~~~

### `_take_frame`

*docstring, linha 487*

~~~~text
A moldura de uma fórmula (um fbox, uma caixa de resposta). Se ela envolve **só**
a fórmula (nenhuma linha de fora da região tem o centro dentro dela) e não passa
dela por mais que ``FRAME_REACH``, entra no recorte (o retângulo da região cresce até
ela). Se cerca texto da região e mais texto de fora, não é simples: o recorte não muda, e a
região fica marcada para o aviso. Só conta a moldura que cerca texto da própria região:
uma que só encosta nela (o ícone de navegação de um slide) não é a dela.
~~~~

### `_take_rules`

*docstring, linha 510*

~~~~text
Os traços finos da fórmula: os que a cruzam (barra de fração, traço de
raiz) e os da caixa em volta dela (``oxed``, uma resposta emoldurada),
a até ``BOX_REACH`` dela e não muito maiores que ela.
~~~~

### `Drawing`

*comentário no fim da linha, linha 593*

~~~~text
só segmentos e retângulos alinhados aos eixos
~~~~

*comentário no fim da linha, linha 596*

~~~~text
tem preenchimento (um fundo, uma tarja), não só o contorno
~~~~

### `Drawing.boxed`

*docstring, linha 600*

~~~~text
Uma moldura: um contorno retangular **sem** preenchimento (o fbox do LaTeX,
uma caixa do Word), de lados maiores que um traço fino.
~~~~

### `RejectedFigure`

*docstring, linha 620*

~~~~text
Desenhos que não viraram figura (moldura, tabela de células, faixa de margem) com as linhas de
texto que estão dentro deles: o texto fica como texto, mas pode ser rótulo de uma figura.
~~~~

### `_frames`

*docstring, linha 659*

~~~~text
As molduras: forma fechada com texto dentro em que os outros desenhos
de dentro (fora outras molduras, uma caixa dentro da outra) ocupam pouco
— um ícone, o filete lateral de uma caixa de destaque. Uma forma preenchida e compacta
(``_figure_frame``: a lousa, a etiqueta) não é moldura.
~~~~

*comentário, linha 664*

~~~~text
O centro de um trecho dentro basta: o retângulo do texto de uma etiqueta
("2.1", "Ver solução") costuma passar da forma justa em volta dele, e o
número de um selo ("1") pode ser só o começo de uma linha comprida.
~~~~

### `_flow_diagrams`

*docstring, linha 689*

~~~~text
Os fluxogramas da página: as caixas (``nodes``: molduras e formas com texto) ligadas por setas e linhas que
**encostam** nelas (``FLOW_TOUCH``). Uma componente conexa com duas caixas ou mais e ao menos um conector é um
fluxograma; se duas caixas se encostam (as células de uma tabela), não é. O conector é um traço fino e curto, ou a
ponta de uma seta (uma forma preenchida minúscula).
~~~~

*comentário no fim da linha, linha 716*

~~~~text
duas caixas não se ligam entre si: só por um conector
~~~~

### `_flow_diagrams.connector`

*comentário, linha 697*

~~~~text
Um traço, ou uma linha em cotovelo (dois segmentos), curta: a seta que sai de uma caixa. Um contorno retangular não.
~~~~

### `_drawn_box`

*docstring, linha 736*

~~~~text
Uma moldura desenhada em quatro traços (o ``oxed`` do LaTeX em volta
de uma resposta): só retas, duas horizontais e duas verticais, com texto
dentro. Uma tabela tem mais traços que isso.
~~~~

*comentário, linha 748*

~~~~text
Mais que quatro traços: a moldura (quatro traços que se encontram nos cantos) e, além dela, só barras de
fração ("\\boxed{1/5}": a barra do 1/5 dentro, a da fração vizinha, "3/15", ao lado).
~~~~

### `_rectangle_of_strokes`

*docstring, linha 765*

~~~~text
Quatro traços finos — duas horizontais e duas verticais — que se encontram nos cantos: ``(retângulo, índices)``.
~~~~

### `_framed_strokes`

*docstring, linha 784*

~~~~text
Os traços de uma moldura de quatro traços com texto dentro (o ``\boxed`` do LaTeX) e as barras de fração que
estão dentro dela. O filtro de sublinhados os tomaria por sublinhado (o traço de cima fica sob a linha de cima; a
barra, sob o numerador), e a moldura sobraria desfalcada, como "figura" de três traços.
~~~~

### `_fraction_bar`

*docstring, linha 806*

~~~~text
Um traço horizontal fino e curto com texto sobreposto a ele logo acima **e** logo abaixo: a barra de uma fração.
O texto é o de um trecho (``Span``), e não o de uma linha: "15 = 1" tem o denominador de uma fração e o numerador
de outra.
~~~~

### `_beside`

*docstring, linha 844*

~~~~text
O vão entre duas figuras lado a lado (mesma faixa vertical, perto), ou
``None``.
~~~~

### `_stacked_figures`

*docstring, linha 853*

~~~~text
O vão entre duas figuras empilhadas (a mesma faixa horizontal, perto),
ou ``None``.
~~~~

### `_split_band`

*docstring, linha 867*

~~~~text
Os ícones de navegação do rodapé de um slide (desenhos inteiros na faixa de margem) ficam perto de uma caixa de
resposta ("\boxed{18}") acima deles e a agrupavam numa "figura" de caixa e ícones. Um grupo que mistura desenhos
da faixa com uma moldura de texto se divide, a menos que os da faixa encostem nela. Uma figura de verdade que passa
da faixa (o banner do alto da capa) não é moldura de texto, e continua inteira.
~~~~

### `_merge_side_by_side`

*docstring, linha 889*

~~~~text
Junta figuras lado a lado ou empilhadas, perto e sem prosa no vão: uma
figura feita de partes separadas (os três triângulos de palitos, as
fileiras do Conjunto de Cantor) é uma figura só. Os ícones da faixa de margem não se juntam a uma moldura de texto.
~~~~

*comentário no fim da linha, linha 903*

~~~~text
o rodapé (a faixa de margem) não vira parte da caixa de resposta de cima
~~~~

### `_is_underline`

*docstring, linha 922*

~~~~text
Um traço fino logo abaixo de um trecho de texto, cobrindo ao menos
metade dele sem passar dele: um sublinhado (de um link, de um título), não
uma figura. Um traço curto embaixo de uma linha comprida não é.
~~~~

### `_strokes`

*docstring, linha 941*

~~~~text
Os traços finos horizontais que se emendam na mesma altura, juntos: um
sublinhado de link vem desenhado em pedaços, um por trecho da palavra.
~~~~

### `_in_a_text_row`

*docstring, linha 970*

~~~~text
A linha curta está na mesma linha visual de uma linha comprida de
texto (perto, na mesma altura): é um pedaço da frase ("e a2 = 5."), e
não o rótulo de uma figura logo abaixo.
~~~~

### `_side_label`

*docstring, linha 984*

~~~~text
Um rótulo comprido ao lado da figura: curto o bastante (``SIDE_LABEL_MAX_CHARS``), com o centro na
altura da figura, colado a ela (até ``LABEL_REACH``), que não termina uma frase ("." ou "!") e não está
na mesma linha visual de uma linha de prosa. Uma frase do texto que passa ao lado da figura não é rótulo.
~~~~

*comentário no fim da linha, linha 992*

~~~~text
o marcador de um exercício ou de uma alternativa nunca é rótulo de figura
~~~~

### `_is_label`

*docstring, linha 1001*

~~~~text
Um rótulo da figura: curto e dentro dela ou colado a ela (sem ser
pedaço de uma frase); uma linha comprida (de prosa) só se estiver
inteira dentro dela.
~~~~

### `_lone_rectangle`

*docstring, linha 1020*

~~~~text
Um retângulo sozinho — o fundo de uma caixa, a barra de um título.
~~~~

### `_bar`

*docstring, linha 1029*

~~~~text
Um retângulo sozinho e comprido (8 para 1 ou mais): uma barra, que não
entra na junção com uma figura vizinha. Um quadrado sozinho entra — os
três blocos coloridos de um exercício são uma figura.
~~~~

### `_drawn`

*docstring, linha 1040*

~~~~text
O grupo tem cara de desenho: não é um ponto ou um ícone (lado maior
abaixo de ``FIGURE_MIN_SIDE``) nem um traço só (um lado de até ``THIN``).
~~~~

### `_words_inside`

*docstring, linha 1051*

~~~~text
As palavras (três letras ou mais, com alguma minúscula) das linhas cujo centro está dentro de ``box``.
~~~~

*comentário no fim da linha, linha 1058*

~~~~text
"III" (um algarismo romano) não é palavra
~~~~

### `_figure_frame`

*docstring, linha 1063*

~~~~text
Uma forma **preenchida** e compacta com texto dentro é parte de uma figura (a lousa de uma questão,
uma etiqueta com preço, a moldura de um quadro, o mostrador de um relógio), e não uma moldura de página:
preenchida (uma moldura de título, só contorno, continua moldura), de área entre
``FRAME_FIGURE_MIN_AREA`` (abaixo disso é o número num círculo, um selo) e ``FRAME_FIGURE_MAX_PAGE_SHARE``
da página, de proporção até ``FRAME_FIGURE_MAX_ASPECT`` (uma barra de título ou uma faixa comprida
não passa) e com no máximo ``FRAME_FIGURE_MAX_WORDS`` palavra de texto dentro: duas ou mais é uma
caixa de texto (o quadro de destaque de um enunciado), que continua moldura.
~~~~

### `_flat`

*docstring, linha 1084*

~~~~text
Um traço fino ou uma barra comprida: o filete e a faixa de um cabeçalho ou de um rodapé.
~~~~

### `page_columns`

*docstring, linha 1112*

~~~~text
As colunas da página, da esquerda para a direita, como ``(x0, x1)``; lista vazia se há uma coluna
só (ou nenhuma que dê para reconhecer). Duas colunas: dois grupos de ao menos ``COLUMN_MIN_LINES``
linhas de corpo, com margens esquerdas afastadas em ``COLUMN_MIN_SEPARATION`` da página, e o texto
de um grupo não passa da margem do outro.
~~~~

*comentário no fim da linha, linha 1141*

~~~~text
o texto da esquerda passa da margem da direita: não são colunas
~~~~

### `column_of`

*docstring, linha 1146*

~~~~text
O índice da coluna em que a caixa está; ``None`` se não há colunas ou se ela atravessa mais de
uma (uma figura da largura da página, um título).
~~~~

### `figure_regions`

*docstring, linha 1167*

~~~~text
As figuras vetoriais da página. ``used`` são os desenhos que as
fórmulas já levaram; ``images``, os retângulos das imagens do PDF (uma
figura que já é imagem não é recortada de novo); ``formulas``, os
retângulos das fórmulas (um desenho dentro de uma fórmula é dela).

``rejected``, se dado, recebe os desenhos que **não** viraram figura mas têm pouco texto dentro (duas
linhas ou mais, cada uma de até ``SIDE_LABEL_MAX_CHARS`` caracteres e no máximo ``FIGURE_MAX_PROSE`` no total:
mais que isso é uma caixa de texto, e não rótulo): o texto continua texto, e quem chama o marca como "possivelmente de uma figura vetorial não
reconhecida".
~~~~

*comentário, linha 1179*

~~~~text
A faixa de margem é dos elementos de página (o filete do cabeçalho, a faixa do rodapé): traços
finos e barras. Uma forma compacta na faixa entra, e é a figura inteira que se decide depois: uma
figura que passa da faixa (o mostrador de um relógio no alto da página) não perde as bordas.
~~~~

*comentário, linha 1183*

~~~~text
Os traços de uma moldura com texto dentro (o \boxed) não são elemento de página, mesmo com um lado na faixa de margem.
~~~~

*comentário no fim da linha, linha 1202*

~~~~text
as formas preenchidas com texto dentro que não são moldura (``_figure_frame``)
~~~~

*comentário, linha 1203*

~~~~text
O que está dentro de uma moldura é enfeite dela (um ícone, um filete):
uma figura de verdade dentro de uma caixa ocuparia mais que
``FRAME_DRAWINGS_SHARE`` dela, e a caixa não seria moldura.
~~~~

*comentário, linha 1211*

~~~~text
Os fluxogramas saem antes: caixas ligadas por setas são uma figura só, e as caixas (molduras) não se perdem.
~~~~

*comentário no fim da linha, linha 1219*

~~~~text
o que não virou figura, com texto dentro talvez
~~~~

*comentário, linha 1222*

~~~~text
Um grupo pequeno demais (um ponto, um ícone, a ponta de um balão) ou que
é só um traço (o filete sob um título) sai antes de juntar figuras
vizinhas: não pode esticar uma figura de verdade.
~~~~

*comentário no fim da linha, linha 1275*

~~~~text
grande demais: não se junta, e o texto fica marcado
~~~~

*comentário no fim da linha, linha 1282*

~~~~text
um retângulo só, ou uma moldura em quatro traços: caixa, não desenho
~~~~

*comentário no fim da linha, linha 1286*

~~~~text
um desenho todo dentro da faixa de margem é elemento de página
~~~~

*comentário no fim da linha, linha 1290*

~~~~text
muitas formas com texto lado a lado: uma tabela, não uma figura
~~~~

*comentário, linha 1295*

~~~~text
Com as formas com texto o grupo estourou o limite de prosa (um fluxograma de caixas de texto):
sem elas, reagrupado, sobram as figuras de antes, e as formas voltam a ser molduras.
~~~~

### `figure_regions.accept`

*docstring, linha 1238*

~~~~text
A figura do grupo, ou ``None``: com os rótulos que ele puxa, e os limites de prosa e de tabela.
~~~~

*comentário, linha 1245*

~~~~text
Um rótulo puxa o vizinho: a figura cresce com cada um até parar.
~~~~

*comentário no fim da linha, linha 1257*

~~~~text
tanta prosa dentro é caixa de texto: o texto fica como texto
~~~~

*comentário no fim da linha, linha 1260*

~~~~text
um rótulo com a seta, um quadro de resposta: o texto fica, e o aviso o marca
~~~~

## `extraction/pdf_scripts.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Sobrescrito e subscrito de um PDF, pela geometria: só números, sem PyMuPDF.

Um PDF não tem "sobrescrito": tem um trecho de texto menor, com a linha de base
deslocada. O LaTeX escreve a_{n+1} como o "a" no corpo e o "n+1" a ~70% do tamanho,
~15% mais embaixo (3^{n-1}: ~35% mais em cima). Um trecho é **sobrescrito** quando é
menor que a base (até ``SCRIPT_SIZE_RATIO`` do tamanho dela) e a linha de base dele
está acima da dela (ao menos ``SCRIPT_MIN_SHIFT`` do tamanho da base), e **subscrito**
quando está abaixo.

A base é o trecho **à esquerda** que o antecede, grande o bastante (os espaços não
contam, e os outros trechos pequenos da mesma sequência "n", "+", "1" são pulados) e
colado a ele (até ``SCRIPT_MAX_GAP`` do tamanho da base). Sem base à esquerda, não há
posição: o primeiro trecho da linha (o número de uma nota de rodapé, o de uma página)
fica na linha, e o marcador de exercício ou de alternativa, nunca é script. É a
posição **inferida**: quem usa registra o aviso.
~~~~

*comentário no fim da linha, linha 25*

~~~~text
deslocamento da linha de base, em fração do tamanho da base
~~~~

*comentário no fim da linha, linha 26*

~~~~text
vão entre a base e o script, em fração do tamanho da base
~~~~

*comentário, linha 27*

~~~~text
Uma base que acaba num operador ou numa pontuação não tem script: o que vem depois
de "=", "+", "(" é um operando (o numerador de uma fração em corpo pequeno), não um
expoente. O espaço no fim também interrompe: o script cola na base.
~~~~

### `ScriptSpan`

*docstring, linha 35*

~~~~text
A geometria de um trecho: o tamanho da fonte, a linha de base (y da origem,
que cresce para baixo) e o intervalo em x.
~~~~

### `_base_of`

*docstring, linha 53*

~~~~text
O trecho à esquerda de ``spans[index]`` que pode ser a base dele, ou ``None``.

Os trechos entre os dois (os outros do mesmo script) precisam estar colados uns
nos outros: um vão maior que ``max_gap`` do tamanho do trecho que o fecha a
esquerda interrompe a busca.
~~~~

*comentário no fim da linha, linha 60*

~~~~text
o trecho mais próximo, ao sair do script, foi um espaço
~~~~

*comentário no fim da linha, linha 65*

~~~~text
um espaço do tamanho do corpo separa: o script cola na base
~~~~

*comentário no fim da linha, linha 70*

~~~~text
o marcador não é base, e um vão interrompe
~~~~

### `positions`

*docstring, linha 85*

~~~~text
A posição de cada trecho de uma linha. ``marker_end`` é o fim, em caracteres
da linha, do marcador de exercício ou de alternativa do começo: ele não é base de
script (o que vem depois do marcador não tem base).
~~~~

## `extraction/pdf_units.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Unidades de parágrafo de uma página de PDF e a ancoragem de figuras: só geometria, sem PyMuPDF.

Uma figura recortada do PDF (``pdf_regions.figure_regions``) entra no fluxo **entre dois parágrafos**: nunca no
meio de um. Para isso é preciso saber onde os parágrafos começam e terminam *antes* de a remontagem
(``pdf_reflow``) rodar. Este módulo repete, sobre as linhas da página, a mesma decisão que ela toma.

**Blocos que continuam o anterior.** O PyMuPDF põe num bloco só as linhas de mesmo recuo: o item "A) Explique … Como
variam a" (primeira linha, com o marcador) e "intensidade dessa força …" (as outras, recuadas) saem em **dois
blocos**, e a remontagem (que trabalha por bloco) os entregava como dois parágrafos — no Word, "a) … Como variam a"
numa linha e "intensidade …" noutra. Um bloco continua o anterior (``continuation_joins``) quando:

- a última linha de cima não termina em pontuação final nem a de baixo abre um marcador (a regra da remontagem);
- a de baixo começa por letra minúscula e tem o mesmo tamanho de fonte;
- o vão entre as duas é de linha de texto (até ``CONTINUATION_MAX_GAP`` da altura, para mais ou para menos: a caixa de
  uma fonte costuma passar da linha), não de parágrafo, e não é de duas linhas lado a lado;
- o bloco de baixo está no mesmo recuo ou recuado (até ``CONTINUATION_MAX_INDENT``), no mesmo lugar;
- a linha de cima chega à borda direita **local** — a das linhas dos dois blocos, a faixa de texto reduzida por uma
  figura ao lado —, e não à da coluna inteira (``CONTINUATION_RIGHT_SLACK``): uma linha curta de verdade termina o
  parágrafo.

**Figura lateral.** Uma figura ao lado do texto (linhas que se sobrepõem a ela na vertical, em faixas horizontais
disjuntas) fica depois do último parágrafo que tem uma linha sobreposta a ela (``lateral_lines``).
~~~~

*comentário no fim da linha, linha 30*

~~~~text
do vão entre o fim de um bloco e o começo do seguinte, em alturas de linha
~~~~

*comentário no fim da linha, linha 31*

~~~~text
pt: o recuo do bloco de baixo em relação ao de cima
~~~~

*comentário no fim da linha, linha 32*

~~~~text
pt: quanto a linha de cima pode ficar aquém da borda direita local
~~~~

*comentário no fim da linha, linha 34*

~~~~text
pt: o ":" no meio da frase só continua se a próxima linha tem o mesmo recuo
~~~~

*comentário no fim da linha, linha 35*

~~~~text
da altura da linha que a figura cobre, para a linha ser "ao lado"
~~~~

*comentário no fim da linha, linha 36*

~~~~text
pt: a linha não passa da borda da figura por mais que isto
~~~~

*comentário no fim da linha, linha 37*

~~~~text
uma linha ao lado é texto de verdade, não um rótulo solto
~~~~

### `soft_colon_lines`

*docstring, linha 67*

~~~~text
As linhas cujo ":" do fim **não** encerra o parágrafo: a próxima linha é do mesmo bloco, tem o mesmo tamanho de
fonte e o mesmo recuo (``CONTINUATION_SAME_INDENT``), não abre um marcador, e esta linha chega à borda direita do
texto (``CONTINUATION_RIGHT_SLACK``): é uma frase com ":" no meio ("ao eixo y: (−a, b); à origem…"), não o
"Sabendo que:" que antecede uma lista, que é curto ou vem seguido de um marcador ou de um recuo.
~~~~

### `continuation_joins`

*docstring, linha 90*

~~~~text
Os blocos de texto que continuam o bloco de texto anterior: ``{índice do bloco: índice do anterior}``.
~~~~

### `paragraph_units`

*docstring, linha 109*

~~~~text
As linhas da página (na ordem nativa) agrupadas nos parágrafos que a remontagem vai entregar.
~~~~

### `snap_before`

*docstring, linha 130*

~~~~text
A figura ia **antes** da linha ``key``. Se ela é a primeira do parágrafo, assim fica; se está no meio dele, a
figura vai para antes do começo do parágrafo (se está mais perto do alto dele) ou depois do fim (se mais
perto do pé): nunca entre duas linhas de um parágrafo.
~~~~

### `snap_after`

*docstring, linha 145*

~~~~text
A figura ia **depois** da linha ``key``: vai para depois do fim do parágrafo dela.
~~~~

### `extend_anchor`

*docstring, linha 152*

~~~~text
Afasta a âncora de uma figura de onde ela separaria peças que andam juntas. ``glued(a, b)`` diz se o parágrafo
``b`` (o seguinte) continua o ``a``: a mesma fileira visual, a linha que é o denominador de uma fração do ``a``,
um fragmento (a linha órfã) ou a mesma fórmula. Depois do parágrafo: segue até o fim da cadeia; antes dele: volta
até o começo dela.
~~~~

### `lateral_lines`

*docstring, linha 170*

~~~~text
As linhas de texto **ao lado** da figura: com ao menos ``LATERAL_MIN_OVERLAP`` da altura sobreposta à dela, e
inteiras à esquerda ou à direita dela.
~~~~

## `extraction/pdf_verse.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Versos de poema: as quebras de linha que não são de parágrafo.

A remontagem (``pdf_reflow``) junta as linhas de um bloco num parágrafo, porque a quebra de uma linha de prosa é só o fim
do espaço, não do texto. Num poema a quebra **é** do texto, e unir os versos ("Dorme, dorme, A palmeira, Dorme, dorme, A
noite inteira.") muda o que o autor escreveu. No PDF de validação do 6º ano do SAS, o poema da questão 2 é um bloco de 6
linhas curtas (76 pt de largura numa página de 500 pt de texto), posto no meio da coluna; o da questão 5, alinhado à
esquerda, vinha um verso por bloco e saía certo.

Um bloco guarda as quebras de linha (``verse_blocks``) se tem **três linhas ou mais** e:

- é **estreito e alinhado**: a largura dele é até 35% da largura do texto da página e as linhas começam na mesma borda
  esquerda (até 3 pt de diferença). Uma linha de prosa só quebra na borda da coluna, e uma coluna de verso curto, bem antes
  dela, só quebra porque o autor quebrou; ou
- é **centralizado**: os **centros** das linhas alinhados (até 3 pt de diferença), as bordas esquerda e direita diferentes, e
  menos de 80% da largura do texto.

Duas linhas ou menos não entram: no PDF do 7º ano do SAS, os blocos estreitos de duas linhas eram o fim de uma fração ("6" e
"do percurso") e rótulos de gráfico, não verso, e a quebra ali tem de continuar sendo um espaço. Medido nos 17 PDFs de
validação: com a regra, só o 6º e o 7º ano do SAS, o guia de isomeria e as chaves de uma lista (C5E2) mudam, sempre com o mesmo
texto sem os espaços.

As linhas do bloco ficam num parágrafo só (a estrofe), separadas por **quebra de linha**, e não por espaço; o parágrafo só
termina num marcador de item ("a)", "1.") ou no fim do bloco, mesmo se um verso termina em ponto.
~~~~

*comentário no fim da linha, linha 32*

~~~~text
pt: bordas que diferem menos que isto são a mesma borda
~~~~

### `_text_width`

*docstring, linha 36*

~~~~text
A largura do texto da página: da menor borda esquerda à maior borda direita das linhas que ficam.
~~~~

### `verse_blocks`

*docstring, linha 51*

~~~~text
Os índices dos blocos de texto cujas quebras de linha são do texto (ver o topo do módulo). ``dropped`` são as linhas
``(bloco, linha)`` retiradas, que não contam.
~~~~

## `extraction/txt_extractor.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Extração de conteúdo de arquivos TXT.

Nesta primeira versão a extração é trivial (leitura direta do texto),
mas mantém a assinatura esperada de futuros extratores (DOCX, PDF,
OCR): receber um caminho de arquivo e devolver um ``RawDocument`` com
texto puro. Não há uma classe base abstrata ainda porque só existe uma
implementação — o contrato (``extract_<formato>(path) -> RawDocument``)
fica documentado no README, e será formalizado em código quando houver
uma segunda implementação real.
~~~~

### `extract_txt`

*docstring, linha 20*

~~~~text
Lê um arquivo TXT e devolve seu conteúdo como RawDocument.

O encoding padrão é ``utf-8-sig`` para que um eventual BOM (comum em
arquivos salvos por editores do Windows) seja descartado na leitura.
Um BOM no início do arquivo impediria o primeiro marcador de
exercício de casar com o início da linha, e o documento inteiro
seria perdido silenciosamente. Arquivos sem BOM são lidos
normalmente.

A leitura usa o modo texto padrão do Python, que normaliza quebras
de linha (CRLF vira LF). Os offsets de ``SourcePosition`` são,
portanto, relativos a esse texto normalizado — não à contagem de
bytes do arquivo original.
~~~~

## `extraction/zip_limits.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Conferência do ZIP de um DOCX (ou modelo) **antes** de abri-lo.

Um ``.docx`` é um ZIP, e um ZIP de poucos KB pode se expandir em gigabytes (uma "bomba"). Esta conferência lê só o
índice do ZIP (os tamanhos que ele declara; o ``zipfile`` não lê mais do que o declarado) e recusa o que passa dos
limites abaixo, sem descompactar nada. Os limites são generosos: um documento real com muitas fotos (imagens JPEG
não se comprimem) tem dezenas de MB, e um ``document.xml`` grande se comprime umas 10 a 30 vezes.

Um arquivo que não é um ZIP, ou que não existe, não é assunto daqui: o leitor dá o erro de sempre.
~~~~

*comentário no fim da linha, linha 20*

~~~~text
descompactado / compactado, de uma entrada...
~~~~

*comentário no fim da linha, linha 21*

~~~~text
...que passa de 1 MiB (uma entrada pequena e repetitiva não conta)
~~~~

### `UnsafeZipError`

*docstring, linha 27*

~~~~text
O ZIP passa dos limites: a mensagem é para o usuário, em português.
~~~~

### `check_zip`

*docstring, linha 31*

~~~~text
Levanta ``UnsafeZipError`` se o ZIP passa de algum limite; não faz nada se está dentro deles, ou se não é
um ZIP legível.
~~~~

## `output/docx_writer.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Geração de um documento Word a partir da representação intermediária.

É a segunda metade do objetivo do projeto: depois de **extrair** a
estrutura de uma lista de exercícios, **reorganizá-la** num documento
novo. A entrada é um ``ExerciseDocument`` — não importa de que formato
ele veio.

Esta camada depende **só de ``domain``** (mais o ``python-docx``, que é
uma dependência externa). Não conhece ``extraction`` nem ``parsing``: um
gerador de saída não pode depender de como o documento foi lido, ou o
mesmo ``ExerciseDocument`` deixaria de valer para qualquer origem.

O que é decidido **aqui**, e não no domínio:

- **Numeração.** Os exercícios saem numerados de 1 em diante, na ordem
  em que estão no documento. O ``identifier`` original (``"3"``, ``"7"``,
  ``"Questão 12"``) não é alterado: ele continua no domínio e no JSON,
  que é o que preserva a rastreabilidade até a origem. Renumerar é uma
  escolha de **exibição**, tomada no momento de escrever o Word.
- **Rótulo das alternativas.** Saem sempre no mesmo estilo, ``a)``
  minúsculo, qualquer que fosse o da origem (``A)``, ``(A)``, ``a)``).
  A **letra** é a do ``label`` do domínio (o rótulo que a origem tinha):
  nunca se rotula de novo por posição quando a origem trazia o rótulo, porque
  isso muda o sentido da questão (``B``, ``C``, ``D`` saem ``b)``, ``c)``,
  ``d)``, e não ``a)``, ``b)``, ``c)``) — um salto ou um começo fora de ``a``
  fica registrado em ``issues`` ("rótulos de alternativa não consecutivos"),
  em vez de ser renumerado em silêncio. Só **sem** rótulo de origem a
  posição decide: ``a)``, ``b)``..., e depois de ``z)``, ``aa)``, ``ab)``...
  (como as colunas de uma planilha).
- **Recortes de um PDF.** Uma fórmula ou figura recortada da página
  (``ExerciseDocument.regions``) vai como imagem ou como o texto extraído
  dela, conforme ``ExamLayout.math`` e ``ExamLayout.figures``; a imagem leva
  o texto da região como texto alternativo.

O **conteúdo**, ao contrário, não é padronizado: negrito, itálico e
tachado de cada bloco são preservados (perdê-los seria regressão, não
normalização), as equações voltam como o mesmo OMML e as imagens voltam com
os mesmos bytes. A única forma de tirar formatação de um item é pedi-lo
explicitamente em ``strip_formatting`` — o que só a interface gráfica faz.

``python-docx`` é uma dependência opcional (extra ``docx``), como na
extração. A verificação do import é repetida aqui de propósito: importá-la
de ``extraction`` criaria justamente a dependência de camada que este
módulo não deve ter.
~~~~

*comentário, linha 86*

~~~~text
Espaçamento entre colunas, em twips (1/20 de ponto): 708 twips ≈ 1,25 cm,
o padrão que o Word grava ao dividir o texto em duas colunas.
~~~~

*comentário, linha 89*

~~~~text
Sem modelo, a página é A4 (210 x 297 mm) com margens de 2 cm: o padrão do ``python-docx`` é Letter, e no Brasil é A4.
~~~~

*comentário, linha 92*

~~~~text
Elementos que, pelo esquema do OOXML, vêm **depois** de ``w:cols`` dentro
de ``w:sectPr``. Só são usados quando a seção ainda não tem um ``w:cols``
para ajustar, para que o novo elemento entre na posição válida.
~~~~

*comentário, linha 108*

~~~~text
Um ``ImageBlock`` pode marcar a posição de um ``w:drawing`` que não é uma
imagem embutida (um gráfico, uma forma, uma imagem vinculada): não há
arquivo a reinjetar. O lugar é marcado com um texto visível, em vez de a
posição sumir do documento gerado sem ninguém notar.
~~~~

*comentário, linha 114*

~~~~text
As formatações que um item pode deixar de levar ao documento gerado. As
três primeiras são os nomes dos campos booleanos de ``TextBlock`` — o mesmo
vocabulário do domínio e do JSON, que é o que a interface gráfica já lê. As
duas últimas são os dois valores de ``TextBlock.vertical_align`` que não
são "na linha": no domínio é um campo só, porque sobrescrito e subscrito se
excluem num caractere, mas um item pode ter os dois em trechos diferentes
("Ca²⁺" ao lado de "H₂O"), e tirar um não obriga a tirar o outro. Aqui é só
a intenção de remover, e não precisa espelhar o modelo.
~~~~

*comentário, linha 124*

~~~~text
Um item de exercício, por posição (a partir de 0): o enunciado é
``(exercício, None)`` e cada alternativa ``(exercício, alternativa)``.
~~~~

*comentário no fim da linha, linha 741*

~~~~text
o "◦" que o LaTeX (pdfTeX) usa para o grau: "135◦"
~~~~

### `MathDisplay`

*docstring, linha 130*

~~~~text
Como as regiões de fórmula recortadas de um PDF vão para o Word.
~~~~

*comentário no fim da linha, linha 132*

~~~~text
em destaque como imagem; inline como texto, e como imagem se o texto não resolveu
~~~~

*comentário no fim da linha, linha 133*

~~~~text
tudo como texto (o comportamento de antes dos recortes)
~~~~

*comentário no fim da linha, linha 134*

~~~~text
toda fórmula como imagem, a inline pela linha inteira
~~~~

### `ExamLayout`

*docstring, linha 139*

~~~~text
Configuração de **formato de saída** do documento gerado.

Fica nesta camada, e não em ``domain``: número de colunas é uma
decisão de como a prova é impressa, não um dado do exercício. O
``domain`` continua independente de formato.

``columns``: 1 (padrão) ou 2. Outro valor é erro, não é ajustado em
silêncio.

``math`` e ``figures`` dizem como exibir as regiões recortadas de um PDF
(``domain.models.Region``) — a extração recorta, a saída decide:
``math`` é um ``MathDisplay`` (padrão: automático); ``figures`` falso
escreve, no lugar de cada figura vetorial, o texto dos rótulos dela. Num
documento sem regiões (TXT, DOCX), nada muda.
~~~~

### `ExamLayout.__post_init__`

*comentário, linha 164*

~~~~text
Aceita o valor em texto ("auto"); um valor desconhecido é erro.
~~~~

### `alternative_label`

*docstring, linha 179*

~~~~text
Rótulo de saída da alternativa na posição ``index`` (0 = a primeira).

A posição é a fonte do rótulo — é isso que padroniza a saída
independentemente do estilo da origem. Trocar o estilo padrão (para
``A)`` ou ``(a)``, por exemplo) é trocar esta função: nada mais no
módulo decide rótulo.

Depois de ``z)`` continua como as colunas de uma planilha: ``aa)``,
``ab)``, ..., ``az)``, ``ba)``, ..., ``zz)``, ``aaa)``. Num PDF real de
validação, um falso exercício juntava mais de 26 itens de lista como
alternativas, e a exportação inteira caía na 27ª.
~~~~

### `output_label`

*docstring, linha 203*

~~~~text
O rótulo de saída da alternativa: a letra que a origem tinha, em minúsculo e com ``)``; só sem
rótulo de origem, o da posição (``alternative_label``).
~~~~

### `write_docx`

*docstring, linha 219*

~~~~text
Escreve ``document`` como um arquivo Word em ``path``.

Recebe o ``ExerciseDocument`` inteiro (e não uma lista de exercícios)
porque as imagens são do documento: cada ``ImageBlock`` aponta para uma
chave de ``document.images``, e sem a coleção não haveria bytes a
reinjetar. O preâmbulo, quando existe, abre o documento gerado.

``strip_formatting`` diz, **por item**, que formatação não deve ir para
o documento: ``{(exercício, alternativa): {"is_bold", ...}}``, com as
posições contadas a partir de 0 e ``None`` no lugar da alternativa para
o enunciado. Os nomes são os de ``FORMATTING_FIELDS``. Um item ausente
sai com toda a formatação original — sem o parâmetro, o resultado é o
mesmo de sempre. Só remove: nunca acrescenta formatação que o bloco não
tinha, e não toca no número do exercício nem no rótulo da alternativa,
que são do estilo de saída e não do item.

As chaves são **posições**, e não o ``identifier`` e o ``label``: são
justamente os casos que o parser sinaliza — identificador repetido no
documento, rótulo repetido no exercício — que tornariam essas chaves
ambíguas.

Levanta ``ImportError`` (com instrução de instalação) se o
``python-docx`` não estiver instalado, e ``ValueError`` se
``strip_formatting`` apontar para um item que não existe ou para uma
formatação desconhecida — um pedido que não pode ser cumprido não é
ignorado em silêncio.
~~~~

*comentário, linha 247*

~~~~text
Um documento é o caso particular de uma prova montada: todos os seus
exercícios, na ordem em que estão, abertos pelo preâmbulo dele.
~~~~

### `ExamItem`

*docstring, linha 261*

~~~~text
Um exercício escolhido para a prova montada, com o documento de onde
ele veio.

O documento de origem é o que resolve as imagens do exercício: a chave de
um ``ImageBlock`` (``word/media/image1.png``) só tem sentido dentro do
documento dele, e dois documentos diferentes costumam usar a mesma chave
para figuras diferentes. Cada exercício busca as suas imagens no seu
próprio documento, e nada colide.
~~~~

*comentário, linha 273*

~~~~text
A habilidade (BNCC) da questão, para o cabeçalho da questão do modelo, se ele tem esse espaço; vazia por padrão.
~~~~

### `write_exam`

*docstring, linha 285*

~~~~text
Escreve uma prova montada com exercícios de um ou mais documentos.

``items`` é a prova, **na ordem final**: a numeração e os rótulos saem
da posição de cada item nesta lista, nunca do ``identifier`` original —
dois exercícios "1" vindos de arquivos diferentes viram, por exemplo, o
3 e o 7 da prova montada, sem colidir em nada.

``preambles`` são os documentos cujo preâmbulo abre a prova, nesta
ordem, antes do primeiro exercício; um documento sem preâmbulo é
ignorado. A escolha de quais entram é de quem chama.

``strip_formatting`` funciona como em ``write_docx``, com as chaves na
posição **da lista final**: ``(item, None)`` para o enunciado e
``(item, alternativa)`` para cada alternativa.

``model`` é um modelo de prova (``pipeline.model.ModelSource``): o documento do
professor é a base da saída (cabeçalho, rodapé, estilos, margens e bordas de página
ficam como estão) e as questões entram no ponto de inserção dele, no estilo dele.
Sem ``model``, o documento é novo, como sempre. As colunas de ``layout`` não valem
com modelo: o modelo manda (``ModelSource.columns`` as pede só para a faixa). Com
modelo, o preâmbulo (o texto introdutório do original) fica de fora, a menos que
``ModelSource.include_preamble``.
~~~~

*comentário, linha 318*

~~~~text
A largura útil depende do layout escolhido agora, e não do documento de
origem: é ela que diz se uma imagem cabe onde vai ser escrita.
~~~~

*comentário no fim da linha, linha 333*

~~~~text
com modelo, o texto introdutório do original não entra (o modelo tem o dele)
~~~~

*comentário no fim da linha, linha 338*

~~~~text
linha em branco entre um preâmbulo e outro
~~~~

*comentário, linha 350*

~~~~text
o texto de abertura da seção (a caixa de explicação antes dos exercícios), sob o título; as figuras
dele seguem a regra de sempre
~~~~

### `_section_style`

*docstring, linha 362*

~~~~text
O estilo do título de seção (``SECTION_TITLE_STYLE``, igual ao Normal; o leitor o reconhece), criado se não existe.
~~~~

### `_sections_before`

*docstring, linha 375*

~~~~text
As seções do documento de origem (PDF) que vêm logo antes deste exercício, isto é, aquele que é o primeiro exercício
depois do título. Se o exercício não está na prova (desmarcado), o título (e o texto de abertura dele) não sai.
~~~~

### `_validated_strip`

*docstring, linha 391*

~~~~text
Confere cada pedido de remoção contra a prova, antes de escrever.
~~~~

### `_apply_page`

*docstring, linha 420*

~~~~text
A4 com margens de 2 cm em toda seção do documento novo (sem modelo; com modelo a página é a dele).
~~~~

### `_apply_columns`

*docstring, linha 429*

~~~~text
Divide a seção em colunas mexendo no ``w:sectPr``.

O ``python-docx`` não expõe colunas, então o elemento ``w:cols`` é
ajustado direto no XML da seção. ``w:num`` é sempre escrito, para que a
saída não dependa do que o modelo padrão da biblioteca traz.
~~~~

### `usable_width_emu`

*docstring, linha 448*

~~~~text
Largura útil de **uma coluna** do documento de saída, em EMU.

É a largura da página menos as margens; com mais de uma coluna, menos o
espaçamento entre elas, dividido pelo número de colunas. É o limite que
uma imagem não pode ultrapassar sem invadir o texto vizinho.

Devolve ``None`` quando a seção não diz o seu tamanho (nenhum limite
conhecido, nada a redimensionar).
~~~~

### `fit_to_width`

*docstring, linha 480*

~~~~text
Reduz proporcionalmente uma imagem mais larga que ``max_width``.

Largura **e** altura encolhem na mesma proporção, para a figura não
distorcer. Uma imagem que já cabe sai como estava: nada é **ampliado**,
porque esticar uma figura pequena só a deixaria borrada.
~~~~

### `_write_exercise`

*comentário, linha 507*

~~~~text
O modelo tem o cabeçalho da questão (número, parênteses, habilidade) num parágrafo, e o enunciado em outro:
o número vai no cabeçalho, e o enunciado sai sem marcador, no formato do enunciado do exemplo.
~~~~

### `_write_marker`

*docstring, linha 549*

~~~~text
O número do exercício ou o rótulo da alternativa, em **negrito**.

Marcador e rótulo não são conteúdo: eles não existem no modelo (o parser
os consome ao identificar o exercício), e o documento gerado escreve os
seus próprios, padronizados. Por isso não há formatação de origem a
reaplicar aqui — o negrito é parte do estilo de saída, como o ``a)``
minúsculo.

Numa prova real, os 50 rótulos (``A)`` a ``E)``) e as 10 linhas
``QUESTÃO N`` estavam em negrito, e o documento gerado saía inteiro sem
destaque nenhum: o rótulo se confundia com o texto da alternativa.
~~~~

### `_write_blocks`

*docstring, linha 577*

~~~~text
Escreve os blocos, na ordem, a partir de ``paragraph``.

Devolve o parágrafo corrente, que muda quando um bloco de texto traz
uma quebra de linha. Um tipo de bloco sem escrita definida é um erro, e
não algo a ignorar — omiti-lo perderia conteúdo em silêncio, como no
exportador JSON.
~~~~

*comentário no fim da linha, linha 587*

~~~~text
frações empilhadas já escritas (as peças delas são vários blocos)
~~~~

*comentário, linha 592*

~~~~text
Uma fração dentro de uma fórmula inline que sai como imagem: a imagem da fórmula (a linha inteira)
já a leva. Se a fórmula ainda não foi escrita, é esta fração que a escreve.
~~~~

*comentário, linha 604*

~~~~text
Uma fração empilhada: o numerador, o espaço e o denominador são três blocos da mesma região.
Escreve-se uma vez, no lugar do primeiro: fração nativa do Word, ou "a/b" em "só texto".
~~~~

*comentário, linha 614*

~~~~text
Opção "imagens" (ou, no automático, uma linha cujo texto não resolveu
bem): a linha inteira da fórmula inline, uma vez, no lugar do primeiro
trecho dela; os outros trechos ficam de fora.
~~~~

*comentário, linha 622*

~~~~text
O recorte volta a ser o texto extraído dele (zero perda).
~~~~

*comentário, linha 628*

~~~~text
O caminho já provado na extração: o XML do nó é completo e
pode ser reinjetado tal e qual. Ele entra no fim do parágrafo,
que é onde está o cursor, preservando a ordem dos blocos.
~~~~

### `fraction_xml`

*docstring, linha 645*

~~~~text
Uma fração nativa do Word (Office MathML: ``m:f`` com ``m:num`` e ``m:den``), em linha. Uma peça com
expoente (``kx²``) ou índice (``D₁``) leva o expoente ou o índice dentro dela (``m:sSup``, ``m:sSub``).
~~~~

### `fraction_xml.part`

*comentário no fim da linha, linha 663*

~~~~text
o expoente ou índice é da palavra que o antecede
~~~~

### `_inline_as_image`

*docstring, linha 680*

~~~~text
Uma fórmula inline vai como a imagem da linha inteira? Em "imagens", sempre; em
"automático", só se o texto dela não resolveu bem (``Region.unresolved``: U+FFFD,
estrutura empilhada, peça de fonte matemática, símbolo sem mapeamento); em "só
texto", nunca.
~~~~

### `_region_as_image`

*docstring, linha 691*

~~~~text
Uma região que substituiu o texto (fórmula em destaque, figura) vai
como imagem? A figura, se ``figures``; a fórmula, se ``math`` não é "só
texto".
~~~~

### `_region_image`

*docstring, linha 701*

~~~~text
O recorte de uma fórmula inline como bloco de imagem, no tamanho em
que ele está na página (1 pt = 12700 EMU).
~~~~

### `_is_paragraph_break`

*docstring, linha 714*

~~~~text
O bloco é o **separador entre parágrafos** do documento de origem?

O modelo distingue dois tipos de quebra de linha, e a diferença é real
no Word: a que separa dois parágrafos e a que é uma quebra manual
(Shift+Enter) dentro de um. A primeira chega como um bloco que é só
``"\n"``, sem formatação, porque não pertence a nenhum run — é o vão
entre dois parágrafos. A segunda chega **dentro** do texto de um bloco,
com a formatação do run onde estava.

Numa lista real o cabeçalho ("Aluno(a): ___ / Turma: ___ /
Professor(a): ___") era um parágrafo só com duas quebras manuais:
transformá-lo em três parágrafos mudaria o espaçamento da prova.

Limitação: um run que seja **inteiro** uma quebra manual é
indistinguível de um separador, e sai como separador.
~~~~

### `_degree_sign`

*docstring, linha 745*

~~~~text
O "◦" (U+25E6) colado a um número vira o símbolo de grau "°" (U+00B0) na **saída** (Word e PDF): na fonte do corpo ele
sai como um círculo minúsculo. Só vale colado a um dígito (``previous`` é o último caractere já escrito no parágrafo); o JSON
guarda o texto original, e o zero-perda continua exato.
~~~~

### `_write_text`

*docstring, linha 760*

~~~~text
Um bloco de texto, com a formatação que ele carrega.

Um separador entre parágrafos abre um parágrafo novo; uma quebra de
linha dentro do texto do bloco vira uma quebra manual (``w:br``), que é
o que ela era. Assim o documento gerado tem a mesma estrutura do
original, e não só o mesmo texto.

``strip`` é a formatação que o usuário pediu para **não** levar ao
documento neste item. Ela só mexe no que o bloco tem: nunca acrescenta
formatação que ele não tinha — e **vence** a do estilo: o que o bloco tinha e foi retirado sai
como um "não" explícito (``w:b w:val="0"``), porque um estilo nomeado do modelo (ou do padrão)
que fosse negrito, por exemplo, o devolveria por baixo. A classificação separador/quebra manual é feita com o bloco
**original** — tirar o negrito de um ``"\n"`` que veio de um run não
pode transformá-lo em troca de parágrafo.
~~~~

*comentário, linha 781*

~~~~text
O ``python-docx`` converte ``"\n"`` em ``w:br`` e ``"\t"`` em
``w:tab`` ao escrever o run, que é exatamente de onde o extrator os
leu como texto. Rede de segurança: um caractere que o XML 1.0 não
admite (um ``\f`` de TXT, um código de fonte sem mapa num PDF) vira
U+FFFD, em vez de derrubar a exportação inteira — a leitura de PDF já
troca e avisa; isto cobre o que chegar de qualquer origem.
~~~~

*comentário, linha 788*

~~~~text
O que o bloco tem e o usuário manteve é escrito como "sim"; o que ele tem e o usuário retirou, como
"não" explícito (o que o bloco não tem não é escrito: nada se acrescenta).
~~~~

### `_vertical`

*docstring, linha 804*

~~~~text
Sobrescrito ou subscrito de um run: mantido, ``w:vertAlign`` com o valor; retirado, ``baseline``
explícito (o ``python-docx`` apagaria a marca em vez de escrever o "não").
~~~~

### `_write_image`

*docstring, linha 820*

~~~~text
Reinjeta a imagem, resolvendo a chave do bloco na coleção do documento.

Os bytes vão como estão: o ``python-docx`` reaproveita a mesma parte
para bytes iguais, então uma figura usada em três alternativas continua
sendo **um** arquivo dentro do ``.docx`` gerado, como era na origem.

O tamanho de exibição do bloco (``wp:extent``, em EMU) é reaplicado —
**desde que caiba**. Ele foi medido no documento de **origem**, cuja
largura não tem nada a ver com a do documento de saída: a mesma figura
que ocupava a folha inteira em 1 coluna transborda numa de 2 e é coberta
pelo texto vizinho. Quando não cabe, encolhe proporcionalmente; quando
cabe, fica exatamente como estava.
~~~~

*comentário, linha 848*

~~~~text
Sem ``wp:extent`` o tamanho seria o nativo do arquivo, que também
pode não caber: é preciso saber qual é para poder limitá-lo.
~~~~

*comentário, linha 860*

~~~~text
O texto alternativo da imagem (``wp:docPr/@descr``): num recorte de
PDF, o texto extraído da região — quem não vê a imagem lê a fórmula.
~~~~

## `output/model_docx.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Modelo de prova por documento: o .docx do professor é a BASE da saída.

O programa abre o modelo com o ``python-docx``, mantém intactas todas as partes que
não precisam mudar (cabeçalhos e rodapés, estilos, numeração, tema, configurações,
propriedades de seção com margens, colunas e bordas de página, imagens do cabeçalho,
campos de página e data) e insere as questões no lugar certo. Nada é reconstruído a
partir de valores inferidos.

Onde as questões entram é um fluxo de **quatro estados** (``make_plan``):

1. ``explicit_marker`` — um parágrafo só com ``{{QUESTOES}}`` (ou ``{{QUESTÕES}}``,
   ``{{EXERCICIOS}}``), no corpo ou numa célula de tabela. É a instrução explícita do
   professor e **sempre** vence; o parágrafo do marcador é removido.
2. ``auto_detected`` — sem marcador, as questões de exemplo do modelo formam uma
   faixa contínua, em nível superior do corpo e com limites claros: elas saem, e as
   novas entram no lugar (os blocos removidos ficam no resultado, e geram aviso). Um
   modelo de corpo vazio, sem marcador, recebe as questões no fim (``append``).
3. ``needs_user_mark`` — nenhuma faixa, ou ambígua (grupos descontínuos, questões em
   tabela, limites incertos): o resultado traz os blocos candidatos, e nada é
   modificado até o professor marcar o lugar (``ManualMark``).
4. ``needs_explicit_marker`` — a posição não é identificável (questões em caixa de
   texto ou controle de conteúdo, ou sem corpo editável): só o marcador resolve, e o
   resultado traz a mensagem pronta, ``MESSAGE_NEEDS_EXPLICIT_MARKER``.

Este módulo não conhece extração nem parsing: quem acha as questões de exemplo é o
pipeline (``pipeline/model.py``), que entrega um ``ExampleScan``.
~~~~

*comentário no fim da linha, linha 63*

~~~~text
o parágrafo do marcador é trocado pelas questões
~~~~

*comentário no fim da linha, linha 64*

~~~~text
a faixa de exemplos é trocada pelas questões
~~~~

*comentário, linha 68*

~~~~text
A mensagem da caixa de diálogo (e da CLI) quando só o marcador resolve.
~~~~

*comentário, linha 75*

~~~~text
O que o professor faz quando o lugar é ambíguo (a CLI e a GUI mostram).
~~~~

*comentário, linha 106*

~~~~text
--- abrir o modelo --------------------------------------------------------------------
~~~~

*comentário, linha 205*

~~~~text
--- os blocos do corpo ---------------------------------------------------------------
~~~~

*comentário, linha 330*

~~~~text
--- caminho de um bloco -----------------------------------------------------------------
~~~~

*comentário, linha 384*

~~~~text
--- o marcador explícito -------------------------------------------------------------
~~~~

*comentário, linha 432*

~~~~text
--- questões fora do corpo comum -------------------------------------------------------
~~~~

*comentário, linha 494*

~~~~text
--- campos ({docente} e companhia) -----------------------------------------------------
~~~~

*comentário, linha 655*

~~~~text
--- fontes do modelo ---------------------------------------------------------------------
~~~~

*comentário, linha 657*

~~~~text
As famílias livres que o LibreOffice embutido traz (build/libreoffice/share/fonts).
~~~~

*comentário, linha 667*

~~~~text
O equivalente livre de uma fonte do Office, só onde o mapa é claro (o do próprio LibreOffice).
~~~~

*comentário, linha 752*

~~~~text
--- o que o modelo tem ----------------------------------------------------------------------
~~~~

*comentário, linha 779*

~~~~text
--- onde as questões entram: o fluxo de quatro estados ---------------------------------------
~~~~

*comentário, linha 1034*

~~~~text
--- estilo das questões ----------------------------------------------------------------------
~~~~

*comentário, linha 1036*

~~~~text
Os nomes (sem acento, no singular) de estilo de parágrafo que o modelo pode trazer.
~~~~

*comentário, linha 1040*

~~~~text
O que se copia do trecho de texto de um exemplo (a fonte e o corpo, a cor e o idioma) e a
ordem em que o esquema do OOXML quer os filhos de ``w:rPr``.
~~~~

*comentário, linha 1049*

~~~~text
O que não se leva de um parágrafo de exemplo: a numeração automática (a saída escreve o
número como texto), a quebra de seção e o histórico de alterações.
~~~~

*comentário no fim da linha, linha 1127*

~~~~text
a largura mínima do "(      )" que o professor preenche
~~~~

*comentário no fim da linha, linha 1129*

~~~~text
"H: EF06CI14 EF06CI12": o rótulo e os códigos
~~~~

*comentário, linha 1340*

~~~~text
--- colunas só na faixa das questões -------------------------------------------------------
~~~~

*comentário, linha 1466*

~~~~text
--- o modelo preparado -------------------------------------------------------------------------
~~~~

### `ModelError`

*docstring, linha 93*

~~~~text
Falha de uso do modelo (arquivo, caminho de bloco, posição), com a mensagem
pronta, em português, para o usuário.
~~~~

### `_normalize`

*docstring, linha 110*

~~~~text
Minúsculas e sem acento: o nome de um estilo ou de um marcador sem diferenciar.
~~~~

### `read_model_bytes`

*docstring, linha 117*

~~~~text
Os bytes do modelo como um .docx (o .dotx tem o tipo de conteúdo trocado), depois de
conferir o formato. Erros de uso viram ``ModelError``.
~~~~

### `open_model`

*docstring, linha 181*

~~~~text
O modelo aberto no ``python-docx``. Um .dotx abre como documento (e é gravado como
.docx).
~~~~

*comentário no fim da linha, linha 188*

~~~~text
a biblioteca levanta tipos variados para um pacote inválido
~~~~

### `has_macros`

*docstring, linha 196*

~~~~text
O pacote traz um projeto de macros (``vbaProject.bin``)?
~~~~

### `body_blocks`

*docstring, linha 209*

~~~~text
Os blocos do corpo, em ordem: tudo o que está em ``w:body`` menos o ``w:sectPr`` final.
~~~~

### `paragraph_text`

*docstring, linha 228*

~~~~text
O texto do parágrafo (os ``w:t`` dele, sem o de caixas de texto aninhadas).
~~~~

### `StyleNames`

*docstring, linha 252*

~~~~text
Os nomes dos estilos do documento, por id.
~~~~

### `StyleNames.__init__`

*comentário, linha 255*

~~~~text
Um estilo sem ``w:name`` (os modelos de verdade têm) fica com o id, e não com ``None``.
~~~~

### `BlockInfo`

*docstring, linha 279*

~~~~text
Um bloco do modelo, como a lista e o resultado o mostram. ``path`` é o caminho:
o índice do bloco no corpo (``12``) ou, para um parágrafo de célula de tabela,
``tabela/linha/coluna/parágrafo`` (``3/0/1/0``).
~~~~

*comentário no fim da linha, linha 284*

~~~~text
"paragraph" | "table" | "cell" | "content_control" | "other"
~~~~

### `list_blocks`

*docstring, linha 306*

~~~~text
Todos os blocos do corpo e os parágrafos das células (um bloco por parágrafo de
célula), com caminho, tipo, estilo e trecho; ``suggested`` marca os candidatos.
~~~~

### `resolve_path`

*docstring, linha 350*

~~~~text
O elemento no caminho e o contêiner dele (o corpo ou a célula).
~~~~

### `is_marker_text`

*docstring, linha 400*

~~~~text
O texto é exatamente o marcador: ``{{QUESTOES}}``, ``{{QUESTÕES}}`` ou
``{{EXERCICIOS}}``, sem diferenciar maiúsculas nem acento (espaços em volta, não).
~~~~

### `find_markers`

*docstring, linha 408*

~~~~text
Os parágrafos de marcador, no corpo ou em célula de tabela, em ordem de documento.
Um marcador numa caixa de texto ou num controle de conteúdo não conta.
~~~~

### `path_of`

*docstring, linha 418*

~~~~text
O caminho de um parágrafo do corpo ou de uma célula (``None`` se está mais fundo).
~~~~

### `_questions_of`

*docstring, linha 444*

~~~~text
Os parágrafos de um contêiner (uma célula, uma caixa de texto) que abrem uma questão: um
"Questão 3" ou "Exercício 3", ou um marcador numérico ("1.", "2)", "3 -") quando o
contêiner também tem alternativas ("a) ..."). Uma lista numerada solta, como as instruções
de um cabeçalho ("1- Leia com atenção"), não é questão.
~~~~

### `question_paragraphs_in_cells`

*docstring, linha 458*

~~~~text
Parágrafos de célula de tabela que abrem uma questão (ver ``_questions_of``).
~~~~

### `question_paragraphs_hidden`

*docstring, linha 468*

~~~~text
Parágrafos de caixa de texto ou de controle de conteúdo que abrem uma questão.
~~~~

### `is_empty_body`

*docstring, linha 477*

~~~~text
Nenhum texto, tabela nem desenho no corpo (só parágrafos vazios, ou nada).
~~~~

### `has_no_editable_body`

*docstring, linha 483*

~~~~text
Há blocos, mas nenhum é um parágrafo comum ou uma tabela: o corpo é só controle de
conteúdo, caixa de texto ou forma.
~~~~

### `field_name`

*docstring, linha 500*

~~~~text
O nome canônico de um campo ({Série} → ``serie``), ou ``None`` se não é um campo.
~~~~

### `normalize_field_values`

*docstring, linha 507*

~~~~text
Os valores por nome canônico; ``data`` = ``auto`` vira a data de hoje (dd/mm/aaaa).
Um nome desconhecido é erro.
~~~~

### `_header_footer_parts`

*docstring, linha 524*

~~~~text
``(rótulo, elemento)`` de cada cabeçalho e rodapé **definido** no modelo, de todas as
seções e variantes (padrão, primeira página, páginas pares), cada parte uma vez.
~~~~

### `story_parts`

*docstring, linha 546*

~~~~text
O corpo e todos os cabeçalhos e rodapés, como ``(rótulo, elemento)``.
~~~~

### `_segments`

*docstring, linha 553*

~~~~text
Os ``w:t`` de cada parágrafo (o mais próximo de cada um), em ordem.
~~~~

### `_token_matches`

*docstring, linha 574*

~~~~text
Os campos de um texto: ``(início, fim, nome canônico)``.
~~~~

### `find_tokens`

*docstring, linha 585*

~~~~text
Os campos achados, por parte do documento, na ordem em que aparecem (a cópia de reserva
de uma caixa de texto não conta em dobro).
~~~~

### `_segment_at`

*docstring, linha 605*

~~~~text
O trecho de texto que contém o caractere em ``offset``: o último que começa nele ou antes
(um trecho vazio no meio começa onde o seguinte começa, e o seguinte vem depois).
~~~~

### `_replace_in_paragraph`

*comentário no fim da linha, linha 620*

~~~~text
de trás para frente: o texto antes não se desloca
~~~~

### `fill_fields`

*docstring, linha 642*

~~~~text
Troca os campos do corpo, dos cabeçalhos e dos rodapés pelos valores. Um campo dividido
em vários trechos de texto sai no primeiro, com a formatação dele; um campo sem valor
fica vazio e é listado. O texto que não é campo não é tocado.
~~~~

### `_theme_fonts`

*docstring, linha 686*

~~~~text
As fontes latinas do tema: ``{"major": ..., "minor": ...}``.
~~~~

### `model_fonts`

*docstring, linha 721*

~~~~text
Os nomes de fonte usados no modelo (estilos, padrões do documento, tema e trechos do
corpo, dos cabeçalhos e dos rodapés), ordenados sem diferenciar maiúsculas.
~~~~

### `font_equivalent`

*docstring, linha 732*

~~~~text
A fonte livre que o LibreOffice embutido usa no lugar de ``name`` (a própria, se já é
uma das embutidas), ou ``None`` se não há equivalente claro.
~~~~

### `font_warnings`

*docstring, linha 742*

~~~~text
Um aviso por fonte sem equivalente livre: vale para a saída em PDF (o Word guarda o nome).
~~~~

### `ExampleExercise`

*docstring, linha 784*

~~~~text
Uma questão de exemplo do modelo, vista pelo extrator: o bloco do corpo (índice) do
parágrafo que abre a questão e os dos parágrafos que abrem cada alternativa.
~~~~

### `ExampleScan`

*docstring, linha 793*

~~~~text
As questões de exemplo que o pipeline achou nos parágrafos de nível superior do corpo.
~~~~

### `ManualMark`

*docstring, linha 800*

~~~~text
A marcação do professor: o bloco (``path``), o modo (``before``, ``after``, ``replace``)
e, só em ``replace`` e em nível superior, o bloco final (``through``) de uma faixa de
exemplos a substituir.
~~~~

### `Insertion`

*docstring, linha 811*

~~~~text
O ponto de inserção, resolvido: dentro de ``container`` (o corpo ou uma célula), antes
ou depois de ``reference`` (ou no fim), e o que sai (``remove``).
~~~~

### `ModelPlan`

*docstring, linha 822*

~~~~text
O resultado estruturado do fluxo, que a GUI também reutiliza.

``status`` é um dos quatro estados; ``mode`` diz como as questões entram (``marker``,
``auto``, ``append``, ou o modo da marcação do professor: ``before``, ``after``,
``replace``); ``candidates`` são os blocos sugeridos quando o professor precisa marcar;
``removed`` são os blocos que o modo automático ou ``replace`` tira (resumo de cada um);
``message`` é o texto pronto para a caixa de diálogo dos estados ``needs_*``.
``ready`` diz se já se pode inserir (os estados ``needs_*`` só com uma marcação válida).
~~~~

### `_detect_range`

*docstring, linha 866*

~~~~text
A faixa contínua das questões de exemplo (primeiro e último bloco) e, se não é clara,
os motivos. Contínua: só parágrafos entre a primeira e a última questão, sem título no
meio, e só parágrafos vazios entre uma questão e a seguinte. Limite claro: depois da
última questão vem o fim do corpo, uma tabela, um parágrafo vazio, uma quebra de seção
ou um parágrafo de outro estilo.
~~~~

### `make_plan`

*docstring, linha 949*

~~~~text
O fluxo de quatro estados sobre o modelo aberto. Não altera o documento: o plano traz
o ponto de inserção, e quem insere é o ``PreparedModel``.
~~~~

### `find_named_style`

*docstring, linha 1060*

~~~~text
O nome do estilo de parágrafo do modelo que bate com um dos nomes (sem diferenciar
maiúsculas, acento nem plural), ou ``None``.
~~~~

### `RoleStyle`

*docstring, linha 1071*

~~~~text
De onde sai o formato de um papel (enunciado ou alternativa): ``named`` (estilo do
modelo), ``examples`` (formato das questões de exemplo, como formatação direta) ou
``default`` (o Normal do modelo com os padrões do gerador).
~~~~

### `_first_text_runs`

*docstring, linha 1089*

~~~~text
O trecho do marcador (o primeiro com texto) e o primeiro trecho de texto depois dele.
~~~~

### `derive_from_example`

*docstring, linha 1105*

~~~~text
O formato de um parágrafo de exemplo (a formatação de parágrafo e a fonte do texto) e se
o marcador dele (o número) está em negrito. Sem formatação própria: ``default``.
~~~~

### `is_header_text`

*docstring, linha 1134*

~~~~text
O texto do parágrafo que abre uma questão de exemplo é só um **cabeçalho** ("Questão 01 (2 pts) H: EF06CI14"):
o marcador e, no máximo, parênteses e códigos — sem a pergunta. Uma pergunta ("1. Quanto vale 1 + 1?") tem
palavras fora dos parênteses ou termina em "?".
~~~~

### `HeaderStyle`

*docstring, linha 1151*

~~~~text
O cabeçalho da questão do modelo ("Questão 01 (2 pts) H: EF06CI14", num parágrafo com bordas e fonte
próprias): a formatação do parágrafo e do texto, e o texto do exemplo **só pela forma** — nada dele vai para a
saída: o número é o da questão, os parênteses ficam vazios para o professor preencher, e os códigos depois de
um rótulo ("H:") ficam em branco, ou levam a habilidade escolhida.
~~~~

### `QuestionStyle`

*comentário no fim da linha, linha 1191*

~~~~text
o cabeçalho da questão, se o exemplo do modelo tem um
~~~~

*comentário no fim da linha, linha 1192*

~~~~text
avisos da leitura do exemplo (estrutura ambígua, linhas de resposta)
~~~~

### `QuestionStyle.write_header`

*docstring, linha 1204*

~~~~text
Escreve o parágrafo de cabeçalho da questão: a formatação de parágrafo e de texto do exemplo, com o
número da questão (e a habilidade, se o modelo tem o espaço).
~~~~

### `QuestionStyle.prepare`

*docstring, linha 1223*

~~~~text
Antes de escrever o conteúdo: o estilo nomeado, ou a formatação de parágrafo copiada.
~~~~

### `QuestionStyle.finish`

*docstring, linha 1236*

~~~~text
Depois de escrever: a fonte e o corpo do exemplo nos trechos que não os têm.
~~~~

### `detect_header`

*docstring, linha 1257*

~~~~text
A estrutura de uma questão de exemplo com **cabeçalho**: o parágrafo que a abre é só o cabeçalho
(``is_header_text``) e logo abaixo vem o parágrafo do enunciado (vazio ou não), que não é uma alternativa.
Devolve ``(HeaderStyle, RoleStyle do enunciado, avisos)``; ``None`` se o exemplo não tem essa forma (uma
pergunta no próprio parágrafo do marcador: o comportamento de sempre); e, se parece ter cabeçalho mas a
estrutura é ambígua (uma questão de exemplo só, nada entre o cabeçalho e a próxima, tabela no meio, a
alternativa logo abaixo), ``None`` com um aviso.
~~~~

### `build_question_style`

*docstring, linha 1307*

~~~~text
O estilo das questões, por prioridade: (1) estilos nomeados do modelo; (2) o formato das
questões de exemplo, como formatação direta; (3) o Normal com os padrões do gerador.
~~~~

*comentário, linha 1318*

~~~~text
O exemplo tem um cabeçalho da questão num parágrafo e o enunciado em outro: cada papel com o seu formato.
~~~~

### `_section_properties_of`

*docstring, linha 1350*

~~~~text
O ``w:sectPr`` da seção que contém ``element`` (um bloco do corpo) e o parágrafo que o
guarda (``None`` se é o ``w:sectPr`` final do corpo).
~~~~

### `_attach_section`

*docstring, linha 1392*

~~~~text
Põe um ``w:sectPr`` no fim da formatação de um parágrafo (depois de ``w:rPr``, como o
esquema pede).
~~~~

### `trim_trailing_empty_paragraphs`

*docstring, linha 1399*

~~~~text
Tira os parágrafos vazios que sobram no fim do corpo, depois de todo o conteúdo (e antes do ``w:sectPr``
final). Num modelo, eles ficam depois das questões e, se as questões terminam perto do fim de uma página,
vão para a página seguinte e deixam uma **página em branco** no fim. São invisíveis, então tirá-los não muda
o que se vê. Fica de fora (e interrompe a contagem) o que não é parágrafo vazio: uma tabela, um parágrafo
com texto ou desenho, ou um parágrafo que guarda uma quebra de seção. Se o conteúdo anterior é uma tabela,
um parágrafo fica (o Word exige um parágrafo depois de uma tabela no fim do corpo). Devolve quantos saíram.
~~~~

*comentário no fim da linha, linha 1414*

~~~~text
depois de uma tabela no fim do corpo, um parágrafo é obrigatório
~~~~

### `apply_range_columns`

*docstring, linha 1426*

~~~~text
Divide em ``columns`` colunas **só** a faixa de ``first`` a ``last`` (blocos do corpo), com
quebras de seção contínuas, sem mexer na seção do modelo além do necessário: a faixa vira
uma seção com uma cópia das propriedades do modelo (margens, bordas de página, cabeçalhos
e rodapés) e as colunas pedidas; o que vem antes mantém as propriedades originais, e o que
vem depois continua na seção original, que passa a começar continuamente.
~~~~

*comentário, linha 1450*

~~~~text
A seção original (a de ``sect``) agora só tem o que vem depois da faixa.
~~~~

*comentário no fim da linha, linha 1463*

~~~~text
a seção original não pode ficar sem parágrafo
~~~~

### `ModelResult`

*docstring, linha 1471*

~~~~text
O que aconteceu na saída com modelo: estado, modo, blocos removidos, avisos, de onde saiu
o estilo das questões e os campos.
~~~~

### `PreparedModel`

*docstring, linha 1495*

~~~~text
O modelo aberto, com os campos preenchidos e o plano de inserção. O gerador escreve as
questões no fim do corpo (``begin`` e ``finish`` cercam isso) e ``finish`` as leva para o
ponto de inserção, tira o que o plano manda tirar e aplica as colunas da faixa.
~~~~

### `PreparedModel.begin`

*comentário, linha 1509*

~~~~text
Guarda os próprios elementos (e não os ``id``): o lxml só mantém o mesmo objeto
para um nó enquanto alguém o referencia.
~~~~

### `PreparedModel._anchor`

*docstring, linha 1514*

~~~~text
O bloco do corpo em volta do qual as questões entram (``None``: o corpo é vazio).
~~~~

### `PreparedModel.max_width`

*docstring, linha 1527*

~~~~text
A largura útil, em EMU, para uma imagem das questões: a coluna da seção onde entram
(ou a da faixa, se o professor pediu colunas), limitada pela largura da célula.
~~~~

### `PreparedModel.finish`

*comentário no fim da linha, linha 1575*

~~~~text
uma célula precisa terminar num parágrafo
~~~~

## `output/pdf_writer.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Exportação em PDF: o mesmo Word do gerador, convertido pelo LibreOffice.

Não há um segundo gerador. O PDF é o ``.docx`` que ``docx_writer`` já produz
(numeração, rótulos, colunas, equações, imagens, marcas de sobrescrito e
subscrito), convertido por ``soffice --headless --convert-to pdf``. Trocar
isso por um gerador próprio de PDF seria reimplementar o layout inteiro.

O conversor é uma ferramenta externa, e há dois contextos para achá-lo
(``find_soffice``):

1. **Programa empacotado** (PyInstaller, versão em pasta). A cópia reduzida do
   LibreOffice vai em ``libreoffice/`` ao lado do executável e é procurada
   **só ali**, relativa à pasta do próprio programa (não ao diretório de
   trabalho). Se a pasta não existe, o recurso está indisponível: não se cai
   para o PATH, para não usar uma instalação do sistema de outra versão que
   a testada. É o caso da versão em arquivo único, que não inclui o conversor.
2. **Desenvolvimento e CLI** (código-fonte, sem a pasta embutida): o ``soffice``
   do PATH ou das pastas de instalação padrão. Conveniência de quem desenvolve.

A conversão roda com um perfil do LibreOffice **isolado e novo a cada
chamada** (``-env:UserInstallation``), sem console (``CREATE_NO_WINDOW``, para
uma janela gráfica sem terminal), com tempo limite, e não deixa processo para
trás: o ``soffice.exe`` é só um lançador do ``soffice.bin``, e um tempo limite
que matasse só o primeiro deixaria o segundo vivo, então a árvore inteira é
encerrada.

``PdfExportUnavailable`` é um ``ImportError`` — como o ``python-docx`` ausente,
uma dependência que não está aqui — e ``PdfExportError`` é um ``OSError`` — uma
falha ao gravar a saída —, para que as duas interfaces os traduzam pelas
mesmas funções de ``pipeline.messages`` que já tratam esses dois tipos.
~~~~

*comentário, linha 53*

~~~~text
Onde a cópia embutida fica, relativa à pasta do executável.
~~~~

*comentário, linha 56*

~~~~text
O limite de uma conversão. A primeira, com o perfil ainda por criar, leva
alguns segundos na cópia reduzida; 2 minutos é folga para uma máquina lenta
ou um antivírus examinando os arquivos, e ainda assim uma janela parada por
esse tempo é o pior caso, não o normal.
~~~~

*comentário, linha 62*

~~~~text
``CREATE_NO_WINDOW``: sem isso, um programa gráfico (sem console) abriria uma
janela preta de terminal a cada conversão.
~~~~

### `PdfExportUnavailable`

*docstring, linha 68*

~~~~text
Não há LibreOffice utilizável neste contexto. A mensagem já diz por
quê e o que fazer, como a do ``python-docx`` ausente.
~~~~

### `PdfExportError`

*docstring, linha 73*

~~~~text
A conversão foi tentada e falhou (código de saída, PDF que não saiu,
tempo limite).
~~~~

### `is_frozen`

*docstring, linha 78*

~~~~text
O programa roda empacotado (PyInstaller)?
~~~~

### `unavailable_message`

*docstring, linha 84*

~~~~text
Por que não há exportação em PDF, para o contexto em que se está.
~~~~

### `_standard_paths`

*docstring, linha 103*

~~~~text
Onde o instalador do LibreOffice costuma pôr o ``soffice``.
~~~~

### `find_soffice`

*docstring, linha 122*

~~~~text
O ``soffice`` a usar, ou ``None`` se não há nenhum utilizável.

Uma função só para os dois contextos (ver o topo do módulo): primeiro a
cópia embutida, em ``app_dir / libreoffice / program / soffice.exe``; só se
o programa **não** está empacotado é que se cai para o PATH e para as
pastas de instalação padrão.

``app_dir`` é a pasta do executável. Empacotado, é a pasta de
``sys.executable``; no código-fonte não existe (a menos que quem chama
diga qual é), e a busca embutida é pulada.
~~~~

### `require_soffice`

*docstring, linha 156*

~~~~text
O ``soffice`` a usar — o dado, ou o que ``find_soffice`` acha —, ou
``PdfExportUnavailable`` com a mensagem do contexto.
~~~~

### `_kill_process_tree`

*docstring, linha 168*

~~~~text
Encerra o processo e os filhos dele. O ``soffice.exe`` lança o
``soffice.bin``: matar só o primeiro deixaria o segundo vivo.
~~~~

*comentário, linha 180*

~~~~text
``start_new_session`` fez do processo o líder do próprio grupo.
~~~~

### `_run`

*docstring, linha 191*

~~~~text
Roda o comando sem console e com tempo limite. Devolve o código de
saída e o texto de erro. Nunca deixa processo para trás: nem no tempo
limite, nem numa interrupção.
~~~~

*comentário, linha 217*

~~~~text
Qualquer saída anormal (uma interrupção, por exemplo) também não
pode deixar o conversor rodando.
~~~~

### `convert_docx_to_pdf`

*docstring, linha 231*

~~~~text
Converte um ``.docx`` existente em ``pdf_path``.

O PDF só chega ao destino inteiro: é gerado numa pasta temporária, com um
perfil do LibreOffice novo, e copiado para ao lado do destino antes de
substituí-lo — uma falha no meio nunca deixa um PDF pela metade.
~~~~

*comentário, linha 239*

~~~~text
Caminhos **absolutos**: um "-arquivo.docx" relativo, no fim da linha de comando, seria lido como uma opção do
soffice. Vale também para o destino, que não depende do diretório de trabalho do conversor.
~~~~

*comentário, linha 275*

~~~~text
Ao lado do destino, e só então no lugar dele.
~~~~

### `_export`

*comentário, linha 290*

~~~~text
Achar o conversor vem antes de gerar o Word: sem ele, nada a fazer.
~~~~

### `write_pdf`

*docstring, linha 310*

~~~~text
O PDF de ``document``: o mesmo que ``write_docx`` grava, convertido.
Os parâmetros de conteúdo são os de ``write_docx`` (inclusive ``model``: o PDF sai do
Word feito sobre o modelo de prova).
~~~~

### `write_exam_pdf`

*docstring, linha 333*

~~~~text
O PDF da prova montada: o mesmo que ``write_exam`` grava, convertido.
Os parâmetros de conteúdo são os de ``write_exam``.
~~~~

## `parsing/docx_parser.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Ponte entre o DOCX extraído (``RichRawDocument``) e o parser de exercícios.

Nada de regex, de identificação de alternativas ou de regras de
``confidence``/``issues`` é reimplementado aqui. O documento é reduzido
ao texto que um TXT equivalente teria — um parágrafo por linha — e esse
texto passa pelo mesmo segmentador e pelo mesmo parser do TXT. Os
mesmos padrões de ``patterns.py`` decidem onde começa cada exercício e
cada alternativa, e ``confidence``, ``issues`` e posições saem
idênticos aos de um TXT com o mesmo conteúdo.

O que esta camada acrescenta é o que o TXT não tem: depois do parsing, o
texto de cada enunciado, alternativa e preâmbulo volta a ser dividido em
blocos que carregam a formatação (``is_bold``/``is_italic``/``is_strikethrough``
e ``vertical_align``) dos runs de onde veio. Uma equação (``MathRun``) vira um ``EquationBlock`` com o
XML original, e uma imagem (``ImageRun``) vira um ``ImageBlock``, ambos na
posição em que estavam.

Sistema de coordenadas: ``raw_text`` e todas as ``SourcePosition`` de um
documento DOCX referem-se ao texto devolvido por ``document_text()`` —
os textos dos parágrafos unidos por ``"\n"``. É o equivalente, para o
DOCX, do texto do arquivo TXT: a linha ``N`` é o parágrafo ``N`` (salvo
quebras de linha dentro de um parágrafo). Nesse texto cada equação e cada
imagem ocupa um único caractere, ``INLINE_OBJECT_PLACEHOLDER`` (U+FFFC,
"objeto inline"): assim uma alternativa que é só uma imagem não parece
vazia, e o parser de TXT segue sem saber que equações ou imagens existem.

Um exercício que contém imagem é sinalizado em ``issues``, porque o
conteúdo da imagem não é extraído nesta versão — o marcador diz *onde*
havia algo, não *o quê*. Um sobrescrito/subscrito que o extrator **deduziu**
de texto deslocado (e não leu de um ``w:vertAlign``) também vai para
``issues``, uma mensagem por trecho — mas sem rebaixar a confiança.

Consequências conhecidas, todas herdadas de trabalhar sobre esse texto:

- um marcador de exercício é reconhecido no início de uma *linha* do
  texto, ou seja, no início de um parágrafo — e também depois de uma
  quebra de linha manual dentro dele;
- a numeração automática do Word (listas numeradas/com letras) não faz
  parte do texto do parágrafo, então não é reconhecida como marcador;
- só entram parágrafos do corpo do documento: tabelas não fazem parte do
  modelo extraído e são ignoradas, com o que houver dentro delas;
- o rótulo de uma alternativa precisa ser seguido de espaço ou tab: uma
  equação colada ao rótulo (``a)`` + equação, sem espaço) não é
  reconhecida como alternativa, como aconteceria com texto colado.
~~~~

*comentário, linha 91*

~~~~text
Uma equação ou uma imagem não é texto, mas precisa ocupar um lugar no texto
do documento: sem isso, "a) <imagem>" pareceria uma alternativa vazia e as
posições não dariam conta de onde o objeto estava. O caractere U+FFFC
(OBJECT REPLACEMENT CHARACTER) é o padrão Unicode para "um objeto inline
aqui".
~~~~

*comentário, linha 504*

~~~~text
O que cada marca de origem de um parágrafo de DOCX vira em ``issues``; só o texto de tabela, que pode ter
perdido a ordem de leitura, rebaixa a confiança.
~~~~

*comentário, linha 984*

~~~~text
--- enunciados e soluções ---------------------------------------------------------
~~~~

*comentário, linha 986*

~~~~text
A palavra FINAL de um título de seção decide ("Exercícios – Soluções" é de
solução; "Exercícios – Enunciados", de enunciado), sem acento e sem diferenciar
maiúsculas. Só vale para um parágrafo que o extrator marcou como título
(``RawParagraph.is_title``): uma linha curta, isolada e em destaque. Um
"determine uma solução" no meio de um enunciado nunca chega aqui.
~~~~

*comentário, linha 1073*

~~~~text
As respostas de um gabarito que nenhum marcador comum reconhece, no começo da linha: "1-D:", "1-B •" e "1-B |" (número, hífen, letra), "Seção 2 - Questão 1:"
(a seção e a questão dela) e "1 d)" (número, letra e parêntese).
~~~~

*comentário no fim da linha, linha 1080*

~~~~text
uma resposta solta ("1-D" no meio de um texto) não basta: precisa da sequência 1, 2, 3
~~~~

*comentário, linha 1179*

~~~~text
--- títulos de seção: fora do texto dos exercícios ---------------------------------
~~~~

*comentário, linha 1439*

~~~~text
--- o que o árbitro vê do documento ----------------------------------------------------------------------------------------------------------
~~~~

### `Overrides`

*docstring, linha 101*

~~~~text
As decisões do árbitro (``pipeline/arbitro.py``): elas só mudam o **rótulo** de um bloco, nunca o texto. ``drop_markers`` são os
começos de marcador que deixam de abrir exercício (o texto passa a ser do exercício, da seção ou do preâmbulo de antes), ``force_sections``
os de parágrafo-título que passam a abrir seção e ``refuse_sections`` os que deixam de abrir. O texto do documento é o mesmo de qualquer
forma: o que muda é onde cada trecho fica.
~~~~

### `_PlacedRun`

*docstring, linha 113*

~~~~text
Um run de texto não vazio, ou um objeto inline (equação ou imagem),
localizado no texto do documento. Um objeto inline ocupa exatamente um
caractere (o marcador).
~~~~

### `_FlatParagraph`

*docstring, linha 137*

~~~~text
Onde cada parágrafo está no texto do documento, com a página e o
título de seção de ``RawParagraph`` (só PDF).
~~~~

*comentário no fim da linha, linha 145*

~~~~text
de onde veio: tabela, caixa de texto, texto excluído (``RawParagraph.notes``)
~~~~

### `_FlatDocument`

*comentário no fim da linha, linha 152*

~~~~text
mesma ordem de ``runs``; permite busca binária
~~~~

*comentário no fim da linha, linha 154*

~~~~text
mesma ordem de ``paragraphs``; permite busca binária
~~~~

*comentário, linha 155*

~~~~text
Onde um espaço virou quebra de linha, porque as alternativas dividiam a linha com o enunciado
(``parsing/inline_alternatives.py``): um caractere por outro, as posições não mudam.
~~~~

*comentário, linha 158*

~~~~text
Os começos dos parágrafos com mais de uma sequência de rótulos (a última virou as alternativas).
~~~~

### `_paragraph_text_and_bold`

*docstring, linha 164*

~~~~text
O texto de um parágrafo como ``_flatten`` o escreve (cada objeto inline, um caractere) e, por
caractere, se ele é negrito.
~~~~

### `document_text`

*docstring, linha 252*

~~~~text
Texto do documento: parágrafos unidos por ``"\n"``.

É o texto ao qual se referem os offsets e linhas de um documento
DOCX processado; permite reconstituir o trecho de qualquer posição.
~~~~

### `_stripped_span`

*docstring, linha 262*

~~~~text
Trecho ``[start, end)`` sem os espaços das bordas, como
``str.strip()`` (a mesma operação que o parser de TXT aplica).
~~~~

### `_inline_block`

*docstring, linha 271*

~~~~text
O bloco de domínio de um objeto inline extraído.
~~~~

*comentário, linha 275*

~~~~text
Os bytes não vêm para o bloco: ele aponta para a imagem física, que
fica uma vez só em ``ExerciseDocument.images``.
~~~~

### `_blocks_for_span`

*docstring, linha 287*

~~~~text
Divide ``[start, end)`` em blocos, um por run atravessado.

O texto dos blocos de texto, com cada equação contada como o seu
marcador, é exatamente ``flat.text[start:end]``. Os separadores entre
parágrafos (``"\n"``) não pertencem a nenhum run e viram blocos sem
formatação. Uma equação vira um ``EquationBlock`` com o XML original.
~~~~

*comentário no fim da linha, linha 300*

~~~~text
primeiro run que termina depois de start
~~~~

### `_formatted_blocks`

*docstring, linha 332*

~~~~text
Blocos formatados de um trecho, conferindo que o texto é o mesmo
que o parser de TXT já extraiu.

A conferência protege contra deriva: se o parser mudar a forma de
delimitar um enunciado ou alternativa, o DOCX falha alto em vez de
devolver blocos que não correspondem ao texto do exercício.
~~~~

### `_format_exercise`

*comentário, linha 369*

~~~~text
O mesmo casamento do parser de TXT: a posição da alternativa
inclui o rótulo ("a) "), que não faz parte do texto dela.
~~~~

### `restored_characters_issue`

*docstring, linha 407*

~~~~text
A contagem do que a tabela de fonte restaurou, por caractere, em ordem de aparição.
~~~~

### `_note_restored_characters`

*docstring, linha 428*

~~~~text
Uma mensagem por exercício com o que a tabela de fonte restaurou (a ligatura,
as aspas, o travessão que o PDF não mapeava) e confiança média: o texto foi
reconstruído por uma tabela, não lido.
~~~~

### `_script_groups`

*docstring, linha 445*

~~~~text
Os trechos de script que a geometria deduziu, cada sequência de runs coladas
("n", "+", "1" de a_{n+1}) contada uma vez.
~~~~

### `_script_example`

*docstring, linha 464*

~~~~text
O primeiro trecho entre colchetes, no meio de um pedaço da linha.
~~~~

### `_note_geometry_scripts`

*docstring, linha 477*

~~~~text
Uma mensagem por exercício, com a contagem e o primeiro exemplo, e confiança
média: sobrescrito e subscrito vieram da geometria do PDF (tamanho e linha de
base), não de uma marcação do arquivo.
~~~~

### `_origins`

*docstring, linha 519*

~~~~text
As marcas de origem dos parágrafos que os trechos tocam (um parágrafo vazio entre dois trechos também).
~~~~

### `_count_orphan_lines`

*docstring, linha 572*

~~~~text
As linhas órfãs: só o primeiro trecho de cada uma leva a marca (``extraction/pdf.py``).
~~~~

### `_note_formula_fragments`

*docstring, linha 591*

~~~~text
Uma linha só de número empilhada numa fração ("81.") não abre exercício: ela
fica no texto do exercício em que está, que recebe o aviso.
~~~~

### `_unresolved_inline`

*docstring, linha 599*

~~~~text
As fórmulas inline cujo texto não "resolveu bem" (``Region.unresolved``), cada uma
uma vez: um bloco de texto por trecho da linha aponta para a mesma região.
~~~~

### `_frame_issues`

*docstring, linha 611*

~~~~text
Os avisos das molduras em volta de fórmulas (``Region.frame``): a que entrou no
recorte (a moldura se perde se a fórmula sai como texto) e a que não é simples (cerca
mais que a fórmula: o recorte não a leva). Cada região conta uma vez.
~~~~

### `unresolved_inline_issue`

*docstring, linha 634*

~~~~text
A mensagem da queda para imagem: a contagem e os motivos, também contados.
~~~~

### `_fraction_regions`

*docstring, linha 663*

~~~~text
As frações empilhadas (``Region.fraction``) cujo texto está nos blocos, cada uma uma vez.
~~~~

### `_note_regions`

*docstring, linha 670*

~~~~text
Toda troca de texto por imagem recortada do PDF fica registrada, com
confiança média: quem revisa sabe que ali há uma imagem, e o texto
extraído da região continua no JSON (zero perda). Uma mensagem por
exercício, com a contagem.
~~~~

*comentário, linha 688*

~~~~text
O texto da região que ficou no lugar da imagem também pode ter caractere
sem Unicode (o "\ufffd"): ele não está no fluxo, e o aviso do exercício o conta.
~~~~

### `_restored_in_regions`

*docstring, linha 713*

~~~~text
O que a tabela de fonte restaurou no texto das regiões **display** (a fórmula inline fica no fluxo, onde o
``RawRun`` já conta): o texto que aparece no lugar da imagem foi reconstruído, não lido.
~~~~

### `_preamble_issues`

*docstring, linha 749*

~~~~text
Os avisos do preâmbulo (ele não tem confiança): as mesmas classes dos de um
exercício, uma contagem por tipo — trechos em fonte de matemática, caracteres
trocados por U+FFFD, fórmulas em destaque e figuras recortadas.
~~~~

### `_note_unmapped_characters`

*docstring, linha 812*

~~~~text
Uma mensagem por exercício com quantos caracteres a leitura de PDF
trocou por U+FFFD (``RawRun.unmapped_offsets``) e confiança média: o
símbolo que estava ali (marcador de lista, sinal, parêntese de fórmula)
não está mais no texto. Uma mensagem só, com a contagem — num exercício
com uma expressão montada em peças são dezenas de trocas, e uma por
caractere não diria nada a mais.
~~~~

### `_note_inferred_marks`

*docstring, linha 831*

~~~~text
Registra em ``issues`` cada sobrescrito/subscrito que o extrator
**deduziu** de um trecho deslocado, em vez de ler de um ``w:vertAlign``.

Só registra: a confiança **não** muda. Ela fala da estrutura do
exercício, e aqui a estrutura e o texto estão completos — só a posição
vertical de um trecho foi deduzida, e o pior erro possível é cosmético.
É a diferença para a imagem, cujo conteúdo não é lido.
~~~~

### `_inferred_issue`

*docstring, linha 850*

~~~~text
A mensagem, com o trecho entre colchetes no meio de um pedaço da
linha, para quem revisa achar qual foi — um "2" sozinho não diz qual.
~~~~

### `_note_math_font_spans`

*docstring, linha 867*

~~~~text
Sinaliza cada trecho em fonte de matemática (``RawRun.is_math_font``,
ver ``extraction/pdf.py``) **e rebaixa a confiança** a ``MEDIUM``.

Diferente de ``_note_inferred_marks`` (que só sinaliza): o risco aqui
não é "faltou conteúdo", é "o conteúdo pode estar errado e parecer
certo" — um texto nativo de PDF em fonte de matemática pode ser uma
fórmula com a ordem ou os caracteres corrompidos, mesmo parecendo
uma frase comum. ``flag`` só rebaixa, nunca sobe: um exercício já
``LOW`` por outro motivo continua ``LOW``.
~~~~

*comentário no fim da linha, linha 886*

~~~~text
um aviso por exercício (e não por trecho), com a contagem e o primeiro trecho como exemplo
~~~~

### `_note_unconverted_images`

*docstring, linha 897*

~~~~text
Sinaliza cada imagem de PDF que a extração não conseguiu converter
(``ImageRun.conversion_failed``): o exercício tem uma figura que não vai
para o Word — só a marca do lugar dela. Confiança média, como a imagem
que não é lida.
~~~~

### `_has_displaced_regions`

*docstring, linha 917*

~~~~text
Uma região que a leitura planejou e não emitiu no lugar (``ImageRun.out_of_place``) saiu no fim da página,
para não sumir.
~~~~

### `_note_displaced_regions`

*docstring, linha 931*

~~~~text
O exercício que contém uma região fora do lugar avisa, com confiança média.
~~~~

### `_math_font_issue`

*docstring, linha 938*

~~~~text
Mesmo formato de ``_inferred_issue``: o trecho entre colchetes, com
um pouco do texto em volta, para quem revisa achar qual foi.
~~~~

### `_flag_images`

*docstring, linha 954*

~~~~text
Sinaliza um exercício que contém imagem.

Os bytes da imagem são preservados, mas **a figura não é lida como
texto**: uma fração ou um gráfico colado como imagem numa alternativa
continua ilegível para o parser, e o texto do exercício sai incompleto
mesmo quando a estrutura parece perfeita. Quem revisa precisa olhar a
figura.

Confiança **média**: a segmentação em si continua confiável (o
exercício, o enunciado e as alternativas foram identificados
corretamente); o que falta é entender a figura. ``LOW`` fica reservado
para quando há dúvida sobre a própria estrutura.
~~~~

*comentário, linha 971*

~~~~text
Um recorte de região não é "imagem não lida": o texto dela foi extraído
(``_note_regions`` registra a troca).
~~~~

### `_title_mode`

*docstring, linha 1013*

~~~~text
O tipo que o título abre, ou ``None``: uma palavra de solução em **qualquer** posição do título ("Gabarito comentado")
abre soluções; uma de enunciado só vale como palavra final ("Exercícios", "Lista de questões").
~~~~

*comentário no fim da linha, linha 1017*

~~~~text
um marcador em negrito ("Exercício 5.") não abre seção
~~~~

*comentário, linha 1024*

~~~~text
O título inteiro ("Gabarito comentado", "Resolução dos exercícios"), mas não a linha de resposta de um item ("Resposta: C"),
que tem ":" e só vale pela palavra final.
~~~~

### `_split_resolutions`

*docstring, linha 1037*

~~~~text
Uma linha "Resolução: ..." (ou "Solução: ...") no meio de um enunciado é a resolução dele, colada ao exercício: o
texto a partir dela vira um bloco à parte, com o **mesmo número** (a solução associada ao exercício anterior). Só se
divide um bloco que não é de solução (num gabarito, a "Resolução:" é o texto da própria solução). Devolve os blocos e os
offsets de início dos blocos de resolução criados.
~~~~

### `_answer_key_markers`

*docstring, linha 1084*

~~~~text
As respostas de um gabarito nos formatos de ``_ANSWER_FORMATS``, **só depois do título do gabarito** ("Gabarito", "Respostas"...: um
parágrafo em destaque, ``_is_answer_key_title``) e só como sequência (cada uma o anterior mais 1, ou um 1 que recomeça): um "1-D" no
corpo de um enunciado nunca vira solução.
~~~~

*comentário no fim da linha, linha 1100*

~~~~text
(um 1 depois de um 1 é a mesma resposta repetida, não outra)
~~~~

### `_is_answer_key_title`

*docstring, linha 1109*

~~~~text
O título é o do gabarito ("Gabarito", "Respostas"): tudo depois dele, até o fim do documento, é solução.
~~~~

### `_starts_a_page`

*docstring, linha 1121*

~~~~text
O parágrafo em que está ``offset`` é o primeiro de sua página (sem contar
os títulos de seção)?
~~~~

### `_classify_kinds`

*docstring, linha 1139*

~~~~text
O tipo de cada exercício, e o aviso de quando ele é só um indício.

Os títulos de seção, na ordem do texto, mudam o tipo dos exercícios que vêm
depois deles. Sem título que mude o tipo, a numeração que recomeça em 1 depois
de uma sequência crescente, num exercício que abre uma página, é indício de
outra lista: ``UNDEFINED``, com aviso, e assim até o próximo título. Só com
páginas (PDF): um TXT ou um DOCX nunca recomeça por esse critério.
~~~~

*comentário no fim da linha, linha 1161*

~~~~text
depois do "Gabarito", nenhum subtítulo ("8 · Problemas") devolve o tipo a enunciado
~~~~

### `_is_section_title`

*docstring, linha 1183*

~~~~text
O parágrafo é um título que abre seção: marcado como título pelo extrator,
sem ser um marcador em negrito ("Exercício 5."), e ou com palavra de seção
("Soluções", "Enunciados"...) ou de fonte maior que a do corpo. No preâmbulo
(``keyword_only``), só com palavra de seção: o título de uma prova, no topo,
é do preâmbulo.
~~~~

*comentário no fim da linha, linha 1201*

~~~~text
"EF)", "FUNÇÕES) (8º Ano EF)": o resto de um título que quebrou em vários parágrafos (fecha o parêntese que o anterior abriu)
~~~~

### `_is_chapter_heading`

*docstring, linha 1213*

~~~~text
"1 As quatro operações", "2 Expressões numéricas": o número do capítulo, sem ponto, e o título (um parágrafo em
destaque, curto e sem pontuação final). Fica de fora o que termina em ":" ou "." e o que é um marcador.
~~~~

### `_is_numbered_title`

*docstring, linha 1225*

~~~~text
"1. Plano cartesiano e ponto": um título de seção **numerado** (em fonte de título maior que a do corpo, curto, sem
pontuação final e que não é seguido de alternativas) não é o exercício 1, e a numeração dos exercícios de verdade fica
como está. Um marcador em negrito do tamanho do corpo ("Exercício 5.") continua sendo marcador.
~~~~

### `_cut_point`

*docstring, linha 1243*

~~~~text
Onde o texto de ``[start, end)`` — um exercício ou o preâmbulo — deixa de ser
dele e passa a ser de uma seção: o começo do primeiro título que abre seção
depois do qual não vem alternativa (um título com alternativas depois é uma
linha em destaque do próprio exercício, e fica).
~~~~

### `_title_before_first_exercise`

*docstring, linha 1256*

~~~~text
Onde começa o título de fonte maior que é o **último parágrafo** antes do primeiro exercício, se o preâmbulo tem
outro texto antes dele: é o título da primeira seção ("Língua Portuguesa – Questões de 01 a 10", depois da capa e das
instruções), e não o título do documento. Um título que é o único texto do preâmbulo continua sendo dele.
~~~~

### `_first_chapter_heading`

*docstring, linha 1270*

~~~~text
Onde começa o título "1 Título" (o capítulo 1) no preâmbulo, se há outro texto antes dele: é a primeira seção, e não parte da capa.
~~~~

### `_sections`

*docstring, linha 1282*

~~~~text
As seções de ``[start, end)``, que começa num título: uma por título que abre
seção, cada uma com o texto de abertura que vem até o título seguinte.
~~~~

### `_cut_sections`

*docstring, linha 1308*

~~~~text
Tira os títulos de seção do texto dos exercícios e do fim do preâmbulo.

Devolve os blocos cortados (cada um termina onde o primeiro título de seção dele
começa), as seções, e onde o preâmbulo termina. Só um documento com títulos
(``RawParagraph.is_title``, PDF) tem o que cortar.
~~~~

*comentário no fim da linha, linha 1324*

~~~~text
o preâmbulo termina na primeira seção que existe de fato (uma que o árbitro recusou não é seção: o texto continua no preâmbulo)
~~~~

*comentário no fim da linha, linha 1332*

~~~~text
"1. Título" abre uma seção: não é exercício
~~~~

### `assign_region_kinds`

*docstring, linha 1353*

~~~~text
As regiões com o tipo do exercício a que pertencem (pelos blocos dele);
as do preâmbulo, ou de nenhum exercício, ficam sem tipo.
~~~~

### `parse_docx_document`

*docstring, linha 1367*

~~~~text
Identifica os exercícios de um DOCX extraído, preservando a formatação.

Devolve os exercícios e o preâmbulo (texto anterior ao primeiro
exercício), ambos com o conteúdo em blocos formatados.
~~~~

### `paragraph_spans`

*docstring, linha 1378*

~~~~text
Onde cada parágrafo do documento está no texto corrido (``start``, ``end``): os
parágrafos são separados por uma quebra de linha, e o de um objeto inline ocupa um
caractere. É o que liga a posição de um exercício (``SourcePosition``) ao parágrafo.
~~~~

### `parse_docx_document_full`

*docstring, linha 1388*

~~~~text
Como ``parse_docx_document``, e também as seções: os títulos (só PDF) que
abrem uma parte do documento ("Exercícios – Soluções"), com o texto de abertura
que vem depois deles. Eles saem do texto dos exercícios e do fim do preâmbulo, e
o que tem aqui mais o que tem lá é o texto inteiro.
~~~~

*comentário, linha 1401*

~~~~text
Os títulos que explicam um recomeço de numeração: as seções e os que mudam o tipo (enunciados, gabarito).
~~~~

*comentário no fim da linha, linha 1410*

~~~~text
"Resolução:" colada ao exercício: a solução dele
~~~~

*comentário no fim da linha, linha 1419*

~~~~text
uma solução nunca vira exercício: só avisa
~~~~

### `DocumentView`

*docstring, linha 1445*

~~~~text
O documento como o árbitro (``pipeline/arbitro.py``) precisa vê-lo: o texto corrido, as linhas em volta de um trecho, o parágrafo em
que ele cai e as características de layout que a leitura já tem. Só lê; nada aqui muda a leitura.
~~~~

### `DocumentView.context`

*docstring, linha 1462*

~~~~text
As ``lines`` linhas (não vazias) de antes de ``start`` e de depois de ``end``.
~~~~

### `DocumentView.neighbors`

*docstring, linha 1469*

~~~~text
Os ``n`` parágrafos (não vazios) de antes e os ``n`` de depois do parágrafo em que está ``offset``, no texto de cada um, na ordem do documento; ``None`` no lugar do que não existe
(o começo ou o fim do documento). É o contexto do prompt do árbitro (``pipeline/prompt_arbitro.py``).
~~~~

### `DocumentView.paragraph_text`

*docstring, linha 1483*

~~~~text
O texto do parágrafo em que está ``offset`` (vazio se não há parágrafo).
~~~~

### `DocumentView.section_basis`

*docstring, linha 1489*

~~~~text
Por que um parágrafo-título abre seção (``SECTION_BASES``): uma palavra de seção ("Gabarito", "Exercícios"), a numeração ("1. Título"),
o título de capítulo ("1 Título") ou só a fonte maior que a do corpo, a base mais fraca.
~~~~

### `DocumentView.layout`

*docstring, linha 1502*

~~~~text
As características de layout que a leitura de PDF guarda por parágrafo. Recuo, coluna e tamanho absoluto da fonte não são guardados
(ficam fora, e o pedido do árbitro não os traz).
~~~~

### `DocumentView.axes`

*docstring, linha 1519*

~~~~text
Os dois eixos da confiança de cada exercício (``parsing/structure_axis.py``: leitura e estrutura), por início no texto. Só informação: a confiança do
exercício e o critério de consulta do árbitro não mudam.
~~~~

### `DocumentView.large_titles`

*docstring, linha 1525*

~~~~text
Os parágrafos-título de fonte maior (candidatos a seção que a leitura pode ter recusado).
~~~~

## `parsing/exercise_parser.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Interpretação de cada bloco bruto em um ``Exercise`` estruturado.

O parser preserva o texto original: não corrige ortografia, gramática
ou pontuação. Quando a estrutura identificada é ambígua ou
incompleta, o exercício é marcado com confiança reduzida (ver
``Confidence``) em vez de ser "corrigido" silenciosamente.
~~~~

### `_check_alternative_labels`

*docstring, linha 51*

~~~~text
Verifica se os rótulos das alternativas são únicos e sequenciais.

Rótulo duplicado é um problema estrutural mais sério (confiança
baixa) do que uma sequência apenas fora do padrão A, B, C... (que
ainda assim é sinalizada, com confiança média).
~~~~

### `parse_block`

*docstring, linha 78*

~~~~text
Interpreta um bloco bruto, separando enunciado e alternativas.
~~~~

### `_numeric_identifier`

*comentário no fim da linha, linha 130*

~~~~text
"1.5" (capítulo.item): o capítulo se repete por construção, a numeração não se confere por ele
~~~~

### `flag`

*docstring, linha 139*

~~~~text
Registra um problema legível e rebaixa a confiança do exercício.

A confiança só desce, nunca sobe: um exercício já marcado como
``LOW`` não volta a ``MEDIUM`` porque uma verificação posterior
passou.
~~~~

### `_check_identifier_sequence`

*docstring, linha 152*

~~~~text
Sinaliza (sem corrigir) exercícios cuja numeração não avança de um
em um em relação ao exercício anterior no documento.

A distinção entre os dois casos importa para quem revisa:

- numeração que **avança pulando** (3 depois de 1) costuma ser uma
  prova que de fato omite questões, ou um recorte de documento:
  incomum, mas plausível — confiança média;
- numeração que **regride ou repete** (1 depois de 1) não é uma
  numeração de prova plausível. É o sinal objetivo típico de um
  marcador falso-positivo, como uma lista numerada dentro do
  enunciado sendo lida como início de exercício — confiança baixa.

Em nenhum dos casos a estrutura é "consertada": os blocos continuam
como foram segmentados e o problema fica registrado.

A numeração é conferida **dentro de cada grupo** (``groups``: o tipo do exercício, enunciado ou solução, que recomeça
do 1 por construção) e uma regressão **explicada** por um título de seção ou de gabarito entre os dois exercícios
(``breaks``: os offsets desses títulos) não é sinalizada: a seção recomeça a contagem.
~~~~

### `_check_duplicate_identifiers`

*docstring, linha 201*

~~~~text
Sinaliza exercícios que compartilham o mesmo número no documento.

Todas as ocorrências são marcadas (não só a segunda), porque o
parser não tem como saber qual delas é a "verdadeira" — quem revisa
precisa ver as duas. O número se repete **dentro do mesmo grupo** (``groups``: o tipo do exercício): o enunciado 3 e a
solução 3 de um documento com gabarito não são duplicados.
~~~~

*comentário, linha 209*

~~~~text
O número se repete **dentro da mesma seção**: a numeração que recomeça depois de um título de seção ou de gabarito
(``breaks``) é explicada por ele, como em ``_check_identifier_sequence``.
~~~~

### `check_numbering`

*docstring, linha 231*

~~~~text
As verificações de numeração e de identificador duplicado, depois que o tipo de cada exercício é conhecido
(``parse_exercises(..., check=False)`` as adia): ver ``_check_identifier_sequence`` e ``_check_duplicate_identifiers``.
~~~~

### `invalid_xml_characters`

*docstring, linha 243*

~~~~text
Quantos caracteres que o XML 1.0 não admite (``\x02``, ``\v``...) há no texto dos blocos.
~~~~

### `_check_invalid_xml_characters`

*docstring, linha 249*

~~~~text
Um exercício com um caractere que o XML 1.0 não admite no texto que vai sair avisa quantos são, com confiança
média, como a leitura de PDF: o gerador de Word o troca por U+FFFD e o caractere que estava ali se perde.
Vale para TXT e DOCX (no PDF a leitura já trocou e registrou: não sobra nenhum). Conta o texto **dos blocos**, e
não o do arquivo: um ``\f`` entre dois exercícios é espaço, é aparado e não chega ao Word.
~~~~

### `parse_exercises`

*docstring, linha 263*

~~~~text
Interpreta todos os blocos e verifica consistência entre eles. Com ``check=False``, a numeração fica para
``check_numbering``, que precisa do tipo de cada exercício (só o leitor de PDF/DOCX o sabe).
~~~~

## `parsing/exercise_segmenter.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Segmentação do texto bruto em blocos, um por exercício identificado.

Esta etapa só encontra os limites de cada exercício no texto — não
interpreta enunciado/alternativas. Essa responsabilidade é do
``exercise_parser``.
~~~~

*comentário no fim da linha, linha 34*

~~~~text
menos (hífen, U+2212, travessão), mais, vezes, dividido, igual e relações: uma expressão que não terminou
~~~~

*comentário no fim da linha, linha 95*

~~~~text
um "Q1." ou "(1)" sozinho não abre exercício: a sequência precisa de 1, 2 e 3 (ou recomeçar)
~~~~

*comentário no fim da linha, linha 96*

~~~~text
itens por exercício comum a partir do qual a sequência é de verdade: uma sublista "(1) (2) (3)" em cada um de vários exercícios comuns (3 por exercício) não conta; um título numerado no meio ("2. Dinâmica") não a derruba
~~~~

*comentário no fim da linha, linha 123*

~~~~text
uma numeração de um estilo com 5 itens em sequência ou mais é "a" numeração daquele trecho do documento
~~~~

*comentário no fim da linha, linha 145*

~~~~text
"Questão N" e "Exercício N" (os índices de ``EXERCISE_PATTERNS``): têm a palavra, e um "2." solto não os desfaz
~~~~

*comentário no fim da linha, linha 173*

~~~~text
a sequência com pelo menos 4 vezes os marcadores comuns do documento é a numeração dele
~~~~

*comentário no fim da linha, linha 174*

~~~~text
"1.1 1.2 1.3 1.4": uma decimal solta ("3.14") no começo de uma linha não abre exercício
~~~~

### `RawExerciseBlock`

*docstring, linha 26*

~~~~text
Um exercício ainda não interpretado: apenas seus limites no texto.
~~~~

*comentário no fim da linha, linha 29*

~~~~text
trecho bruto do bloco (marcador + corpo), sem nenhuma alteração
~~~~

*comentário no fim da linha, linha 30*

~~~~text
offset absoluto onde termina o marcador (ex.: "1. ")
~~~~

### `_after_operator`

*docstring, linha 38*

~~~~text
O marcador está no começo de uma linha cuja anterior termina num operador ou numa relação ("0 ≤ x ≤" e, na linha de baixo, "11."): o número
é o operando que a quebra de linha separou do sinal ("x ≤ 11."), não um exercício.
~~~~

### `_find_markers_core`

*docstring, linha 51*

~~~~text
Retorna (start_offset, marker_end_offset, identifier) de cada marcador
de exercício encontrado, ordenados por posição e sem sobreposições.

``blocked`` são trechos ``(início, fim)`` do texto em que nenhum marcador
abre exercício: o de uma linha que o PDF mostra como parte de uma fração.
~~~~

*comentário no fim da linha, linha 73*

~~~~text
sobreposição com marcador já aceito: ignora
~~~~

*comentário, linha 78*

~~~~text
"1.1", "1.2"... (capítulo.item): os marcadores comuns dentro da sequência ("1. 8 ÷ 5 = 1 (sobra 3)", os passos de uma conta) são parte dos itens
e fora dela também, se a sequência é muito mais longa que eles (um exemplo resolvido, antes do 1.1, com "1. 8 ÷ 5 = 1").
~~~~

*comentário no fim da linha, linha 87*

~~~~text
várias sublistas, uma por exercício comum
~~~~

### `_weak_chain`

*docstring, linha 100*

~~~~text
Os marcadores "fracos" (``Q1.``, ``(1)``) que formam sequência: cada um é o anterior mais 1, e um 1 recomeça a conta
(numeração por seção). Os de um estilo só (o que tem a sequência mais longa). Um "(1)" que é número de equação, no meio
de outra numeração, ou um "Q1" solto não entram.
~~~~

### `_style_runs`

*docstring, linha 127*

~~~~text
Por estilo de marcador, os trechos contínuos de sequência: cada marcador é o anterior mais 1, a partir de um 1 (que abre outro
trecho, como a numeração do gabarito que recomeça). Um "1 2 3 1 2 3" de passos repetidos dá trechos curtos.
~~~~

### `_drop_inside_other_styles`

*docstring, linha 149*

~~~~text
Um marcador de estilo **fraco** ("N.", "N)", "N -") dentro de uma sequência longa (``STYLE_MIN_CHAIN`` itens ou mais) de um estilo
**forte** ("QUESTÃO 1" a "QUESTÃO 27"), e que não faz parte de uma sequência longa do próprio estilo, não é exercício: são os passos
"2. Calcular o tempo" de uma resolução. O trecho da sequência vai do primeiro marcador dela até o próximo marcador de uma sequência
longa (ou o fim do texto). Nada muda sem uma sequência forte longa: um documento curto, ou de um estilo só, fica como está.
~~~~

### `_dotted_chain`

*docstring, linha 179*

~~~~text
Os marcadores "capítulo.item" ("1.5", "2.3") que formam sequência: o item cresce de um em um dentro do capítulo, e um
capítulo novo é o anterior mais 1 com o item recomeçando em 1 (ou um 1.1 que recomeça tudo, como o gabarito). O que não
entra na sequência (uma decimal solta, "3.14") fica de fora.
~~~~

### `_find_markers`

*docstring, linha 198*

~~~~text
Os marcadores comuns (``_find_markers_core``) mais os ``extra`` (as respostas de um gabarito, ver
``parsing/docx_parser.py``): um ``extra`` que cai dentro de um marcador já achado não entra.
~~~~

### `segment_exercises`

*docstring, linha 211*

~~~~text
Divide o texto em blocos, um por exercício identificado.

Cada bloco vai do início do marcador de um exercício até o início
do marcador do próximo (ou até o fim do texto, para o último).
~~~~

### `extract_preamble`

*docstring, linha 237*

~~~~text
Devolve o texto anterior ao primeiro exercício, se houver.

Cabeçalho da prova, instruções gerais ou qualquer conteúdo que não
pertença a um exercício. Devolve ``None`` quando não há nada além de
espaços em branco antes do primeiro marcador — ou quando o documento
inteiro é um preâmbulo vazio.
~~~~

## `parsing/inline_alternatives.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Alternativas na mesma linha do enunciado: onde dividir.

Em muito PDF (e em muito DOCX digitado) o enunciado e as alternativas dividem a linha: ``Qual delas é
verdadeira? a) I   b) II   c) III   d) IV``, ou só o ``a)`` fica depois do enunciado e as outras vêm em
linhas seguintes. O parser só reconhece um rótulo no **início de uma linha**, então o ``a)`` ficava
dentro do enunciado e as demais alternativas começavam em ``b)``: o sentido da questão mudava.

Esta função diz em que caracteres do parágrafo a linha deve ser quebrada. A quebra **troca o espaço**
que vinha antes do rótulo por ``"\n"`` (um caractere por outro: as posições não mudam, e nada é
apagado), e o parser então vê cada rótulo no início da sua linha. A regra é conservadora, porque
``a)`` no meio da prosa ("resolva o item a) do problema") é comum:

- o **primeiro** rótulo é ``a`` ou ``A``, com ``)`` e depois um espaço (a forma de ``ALTERNATIVE_PATTERN``),
  e vem logo depois de um **fim de frase** (``?``, ``:``, ``.``, ``!``) ou do fim de um trecho em
  **negrito** (o enunciado) — nada de ``a)`` depois de uma palavra qualquer;
- tem de haver a **sequência**: ``b)`` (mesma caixa, mesma forma ``(b)`` ou ``b)``) no mesmo parágrafo,
  depois do ``a)``, ou no começo do parágrafo seguinte; e assim por diante, ``c)``, ``d)``, ``e)``,
  cada um separado dos demais por texto (a alternativa), e não por uma conjunção solta ("a) e b)");
- um parágrafo que já **começa** por ``a)`` e traz ``b)`` e ``c)`` na mesma linha também é dividido
  (a fileira ``a) 14  b) 20  c) 30``), com no mínimo três rótulos na sequência;
- se o parágrafo tem **mais de uma** sequência assim ("Considere os pontos: (a) x > 0 e (b) y > 0. Qual a
  relação? a) I b) II c) III"), as alternativas são a **última** (ficam no fim do enunciado), e as anteriores
  continuam como texto do enunciado; o parser avisa (``MULTIPLE_ISSUE``).
~~~~

*comentário, linha 33*

~~~~text
Um rótulo no meio da linha: "a)" ou "(a)", seguido de espaço ou tab (como ALTERNATIVE_PATTERN).
~~~~

*comentário, linha 36*

~~~~text
O que separa dois rótulos de uma frase em prosa ("a) e b) do item"), e não duas alternativas.
~~~~

*comentário, linha 38*

~~~~text
A quantidade mínima de rótulos na sequência: depois de um fim de frase, a) e b); num parágrafo que
já começa por a), a), b) e c).
~~~~

### `_is_sentence_end`

*docstring, linha 51*

~~~~text
O que vem antes do rótulo (sem os espaços) termina uma frase ou um trecho em negrito.
~~~~

### `_same_form`

*docstring, linha 67*

~~~~text
Mesma caixa e mesma forma de parênteses: ``a)`` seguido de ``b)``, ``(A)`` de ``(B)``.
~~~~

### `_sequence`

*docstring, linha 75*

~~~~text
Os rótulos que continuam a sequência de ``first`` no mesmo parágrafo: ``b)``, ``c)``…, cada
um precedido de espaço e separado do anterior por texto de verdade.
~~~~

### `_next_paragraph_continues`

*docstring, linha 94*

~~~~text
O parágrafo seguinte começa pelo rótulo seguinte da mesma forma (``b)`` depois de ``a)``).
~~~~

### `inline_alternative_plan`

*docstring, linha 109*

~~~~text
As posições, em ``text``, do espaço que deve virar uma quebra de linha antes de cada rótulo de
uma sequência de alternativas na mesma linha, e se havia **mais de uma** sequência candidata (então
vale a última: as alternativas ficam no fim do enunciado, e as anteriores, como "(a) x e (b) y" na
prosa, continuam no texto). ``bold`` diz, por caractere, se ele é negrito; ``next_text`` é o parágrafo
seguinte (para o caso do ``a)`` no fim do enunciado e do ``b)`` na linha de baixo). Lista vazia: nada
a dividir.
~~~~

### `inline_alternative_breaks`

*docstring, linha 139*

~~~~text
As posições de ``inline_alternative_plan``, sem o aviso de mais de uma sequência.
~~~~

## `parsing/structure_axis.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Os dois eixos da confiança de um exercício: **leitura** e **estrutura** (proposta anterior). Só informação: nada aqui muda ``Exercise.confidence``, quem o árbitro consulta ou
a saída do programa.

``Exercise.confidence`` mistura duas dúvidas. A de **leitura** (subscrito inferido pela geometria, figura vetorial recortada, caractere não mapeado, tabela linearizada...) diz que o texto
pode ter saído torto. A de **estrutura** diz que o bloco pode nem ser um exercício. Os sinais de estrutura são:

- ``numeracao``: os avisos que o parser já dá (identificador duplicado, numeração que regride, fora de sequência, solução sem exercício, numeração recomeçada sem título);
- ``estilo_minoritario``: o marcador é de um estilo ("N.") diferente do dominante do documento (o da sequência mais longa, com 5 itens ou mais: "Questão N") e forma só uma sequência curta (menos de 5);
- ``sem_alternativas``: o exercício não tem alternativas num documento em que pelo menos metade dos enunciados tem (e pelo menos 3);
- ``texto_de_instrucao``: o texto começa por um verbo de roteiro ("Descarte", "Compare", "Observe"...; não os de problema, como "Calcule" ou "Determine"), sem pergunta nem alternativas.

O nível da estrutura é ``alta`` (nenhum sinal), ``media`` (um) ou ``baixa`` (dois ou mais); o da leitura, ``alta`` (nenhum aviso de leitura) ou ``media`` (algum). Os verbos e o limiar de 5 itens são
heurísticas simples, não ajustadas a nenhum PDF: servem para medir se o eixo separa os erros, o que só se conclui com gabarito por bloco suficiente (ver ``docs/limitacoes-conhecidas.md``).
~~~~

*comentário no fim da linha, linha 24*

~~~~text
uma sequência com 5 itens ou mais é "a" numeração do documento (o mesmo limiar de ``exercise_segmenter.STYLE_MIN_CHAIN``)
~~~~

*comentário, linha 28*

~~~~text
Os avisos que o parser dá sobre a numeração e a estrutura (o resto dos avisos é de leitura).
~~~~

*comentário, linha 38*

~~~~text
Verbos de roteiro (passos de um procedimento), sem acento e em minúscula. Fora de propósito os de problema ("calcule", "determine", "resolva", "encontre", "qual"...).
~~~~

### `marker_style`

*docstring, linha 55*

~~~~text
O estilo do marcador no começo do texto do exercício (o índice em ``EXERCISE_PATTERNS``), ou ``None`` (marcador fraco, capítulo.item, resposta de gabarito).
~~~~

### `_style_runs`

*docstring, linha 83*

~~~~text
Por posição em ``statements``: (estilo, tamanho da sequência a que o exercício pertence). Uma sequência é uma série de exercícios do mesmo estilo cada um com o número
do anterior mais 1; um estilo diferente ou um número que não segue abre outra.
~~~~

### `axes_of`

*docstring, linha 102*

~~~~text
Os eixos de cada exercício, por início no texto do documento (``position.start_offset``).
~~~~

## `pipeline/agpl_3_0.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
O texto integral da GNU Affero General Public License, versão 3.

Cópia literal de https://www.gnu.org/licenses/agpl-3.0.txt (baixada em
2026-10-25). É a licença sob a qual o PyMuPDF/MuPDF é usado na leitura de
PDF; vai junto com o programa (``ExerciseFormatter.exe --licenses`` e
``LICENSE-AGPL-3.0.txt`` no pacote em pasta). Gerado por código, linha a
linha, para não depender de um arquivo de dados no pacote; o SHA-256 do
texto é conferido em ``tests/unit/test_third_party.py``.
~~~~

## `pipeline/arbitro.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Árbitro de blocos: um modelo (ou qualquer outra fonte) escolhe o rótulo de um bloco de confiança média ou baixa, dentre um conjunto fechado.

O que o árbitro **pode** fazer: trocar o rótulo de um bloco que a leitura marcou com dúvida. O que **não** pode: gerar, resumir ou reescrever
texto. O pedido leva o texto do bloco e das linhas em volta, a decisão volta só com um rótulo; a leitura então roda de novo sobre o mesmo documento
com as trocas (``parsing.docx_parser.Overrides``: marcador que deixa de abrir exercício, título que passa ou deixa de abrir seção), e o texto é
sempre o mesmo, só muda onde cada trecho fica. Por isso um árbitro errado nunca faz o texto sumir (``tests/unit/test_arbiter.py`` e
``experiments/zero_perda.py --arbitro`` conferem).

Pontos de decisão (cada um com seu conjunto fechado de rótulos permitidos, ``PONTOS``):

- ``exercicio`` / ``solucao``: um exercício lido com confiança média ou baixa. Trocar para ``passo_de_teoria`` ou ``continuacao`` tira o marcador:
  o texto passa a ser do que vem antes. (Não há troca na outra direção: um parágrafo sem marcador não tem número para virar exercício.)
- ``secao``: uma seção lida só por numeração ou pela fonte maior (as bases fracas de ``DocumentView.section_basis``; "Gabarito" e "Exercícios"
  são confiança alta e não são consultados). Trocar para ``titulo_do_documento``, ``preambulo`` ou ``continuacao`` tira a seção.
- ``titulo_recusado``: um título de fonte maior que a leitura **não** tomou por seção (confiança baixa). Trocar para ``secao`` abre a seção.

Toda troca aplicada vira um aviso ``arbitro_alterou`` no que absorveu o trecho (exercício, seção ou preâmbulo), com o rótulo de antes, o de depois e a
confiança do modelo, e entra em ``ExerciseDocument.arbiter``. ``NullArbiter`` (o padrão) não consulta nada: a leitura é a de sempre.
~~~~

*comentário, linha 52*

~~~~text
O efeito de cada rótulo novo na leitura, por ponto: "drop" (o marcador deixa de abrir exercício), "refuse" (o título deixa de abrir seção) e
"force" (o título abre seção). Um rótulo que não está aqui não muda nada (continuacao <-> preambulo de um título recusado).
~~~~

*comentário, linha 64*

~~~~text
A confiança de uma seção, pela base em que foi lida (``DocumentView.section_basis``): uma palavra de seção é alta; a numeração e o título de
capítulo, média; só a fonte maior, baixa. (As seções não têm confiança própria no modelo do documento; esta é a da política de consulta.)
~~~~

*comentário no fim da linha, linha 74*

~~~~text
caracteres do bloco no pedido: o resto do texto não vai ao modelo
~~~~

### `Pedido`

*comentário no fim da linha, linha 81*

~~~~text
"<ponto>@<início do bloco no texto do documento>"
~~~~

*comentário no fim da linha, linha 87*

~~~~text
"media" ou "baixa" ("alta" só quando se pede uma amostra, ver ``tools/exportar_casos_ambiguos.py``)
~~~~

*comentário no fim da linha, linha 88*

~~~~text
o conjunto fechado; "manter" vale sempre
~~~~

*comentário no fim da linha, linha 90*

~~~~text
as características que a leitura já tem (``DocumentView.layout``)
~~~~

*comentário no fim da linha, linha 91*

~~~~text
o parágrafo em que o bloco começa (o alvo do prompt do modelo: ``pipeline/prompt_arbitro.py``)
~~~~

*comentário no fim da linha, linha 92*

~~~~text
os 2 parágrafos de antes ([-2], [-1]; ``None`` onde o documento não tem)
~~~~

### `Decisao`

*docstring, linha 98*

~~~~text
A resposta do árbitro: um rótulo de ``Pedido.permitidos`` ou ``"manter"``, e a confiança que o modelo diz ter nela.
~~~~

*comentário no fim da linha, linha 102*

~~~~text
não vazio quando o árbitro falhou (tempo esgotado, saída inválida, servidor fora): o rótulo é ``manter`` e a leitura registra o motivo
~~~~

### `NullArbiter`

*docstring, linha 111*

~~~~text
O padrão: não consulta nada e não muda nada.
~~~~

### `FakeArbiter`

*docstring, linha 118*

~~~~text
Para testes: ``respostas`` é um dicionário (``Pedido.id`` ou um trecho do texto do bloco -> ``Decisao``) ou uma função ``Pedido -> Decisao``.
O que não está lá é ``manter``. Guarda os pedidos recebidos em ``pedidos``.
~~~~

### `ArbiterConfig`

*comentário no fim da linha, linha 139*

~~~~text
linhas de contexto antes e depois do bloco
~~~~

*comentário no fim da linha, linha 140*

~~~~text
a confiança mínima do modelo para a troca valer
~~~~

*comentário no fim da linha, linha 142*

~~~~text
o teto por documento (um modelo em CPU leva segundos por consulta): o que passa dele não é consultado e fica como o parser leu
~~~~

### `collect_requests`

*docstring, linha 157*

~~~~text
Os pedidos de um documento lido: um por bloco de confiança em ``levels`` (o padrão é ``config.niveis``: média e baixa).
~~~~

### `_accepted`

*docstring, linha 194*

~~~~text
O efeito da decisão (``EFEITOS``), ou ``None`` se ela não vale: ``manter``, rótulo fora do conjunto fechado, o mesmo rótulo, confiança do
modelo abaixo do limiar ou rótulo sem efeito.
~~~~

### `_note`

*docstring, linha 213*

~~~~text
O aviso vai para o que contém o trecho depois da troca: o exercício, a seção (ou o preâmbulo).
~~~~

### `_note_failures`

*docstring, linha 231*

~~~~text
Um só aviso por documento quando consultas falharam: quantas, o primeiro motivo, e que os blocos ficaram como o parser leu.
~~~~

### `arbitrate`

*docstring, linha 245*

~~~~text
Consulta o árbitro sobre os blocos de confiança média e baixa de ``parsed`` e aplica as trocas que valem (``_accepted``), lendo o documento de
novo com elas. Sem nenhuma troca a leitura de ``parsed`` volta como está.
~~~~

*comentário no fim da linha, linha 251*

~~~~text
(estável) os títulos recusados, de menor prioridade, são os cortados
~~~~

*comentário no fim da linha, linha 285*

~~~~text
a leitura não mudou nada neste ponto (o marcador era de outra origem): não é uma troca
~~~~

## `pipeline/assistente.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
O assistente local (experimental): liga o árbitro de blocos (``pipeline/arbitro.py``) a um modelo ``.gguf`` por meio do ``llama-server`` (``pipeline/llm.py``).

Nada vem dentro do programa: o modelo e o ``llama-server`` são arquivos do usuário. Sem eles, ou sem pedir o assistente, a leitura é exatamente a de sempre
(``NullArbiter``: nenhum árbitro). Quem pede é a CLI (``--assistente CAMINHO.gguf`` ou a variável de ambiente ``EXERCISE_FORMATTER_ASSISTENTE``) ou a caixa
"Assistente local (experimental)" da janela, desligada por padrão e desabilitada enquanto não há modelo configurado.

O ``llama-server`` é procurado, nesta ordem, em ``EXERCISE_FORMATTER_LLAMA_SERVER`` (o caminho do executável), ao lado do modelo, na pasta ``llm`` ao lado do modelo e no ``PATH``.
O teto de 120 consultas por documento é o de ``ArbiterConfig`` e continua valendo.
~~~~

*comentário no fim da linha, linha 23*

~~~~text
o mesmo, com o nome do produto (vale primeiro)
~~~~

*comentário no fim da linha, linha 24*

~~~~text
o caminho do llama-server, ou um comando com {modelo}, {modelo_wsl}, {porta}, {threads} e {contexto} (ver ``llm.expandir_comando``)
~~~~

### `Assistente`

*docstring, linha 30*

~~~~text
O árbitro pronto para usar e o backend por trás dele (``None`` se o árbitro é de outra origem, como nos testes). ``encerrar`` termina o processo do
servidor que o assistente iniciou, se houve.
~~~~

### `modelo_configurado`

*docstring, linha 42*

~~~~text
O caminho do modelo: a opção da linha de comando, a variável de ambiente ou a preferência da janela, nesta ordem; ``None`` se nenhum.
~~~~

### `comando_do_servidor`

*docstring, linha 51*

~~~~text
O modelo de comando de ``PROVARQ_LLAMA_SERVER`` (quando tem chaves, como ``{modelo_wsl}``), ou ``None`` se a variável não existe ou é só o caminho de um executável.
~~~~

### `verificar`

*docstring, linha 73*

~~~~text
(pronto, motivo): há um modelo ``.gguf`` e um ``llama-server`` para ele? O motivo é o texto em português de por que não.
~~~~

### `abrir_assistente`

*docstring, linha 88*

~~~~text
O assistente para o modelo, ou ``(None, motivo)`` se não dá (a leitura segue sem ele). Não inicia nada: o servidor sobe na primeira consulta.
~~~~

## `pipeline/interprete.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Intérprete de pedidos escritos pelo professor: escolhe **uma função** de um registro fechado e seus parâmetros; nunca executa nada por conta própria.

O modelo (quando houver) só devolve JSON ``{"funcao": nome | "nao_entendi", "parametros": {...}}``. Este módulo tem o registro fechado das ações do
programa que fazem sentido receber por texto (``REGISTRO``, as da janela: ``gui_controller.Controller``), o validador estrito (``validar``) e a execução
com confirmação (``executar``). O que não valida (função desconhecida, parâmetro faltando, a mais ou do tipo errado, texto que não é JSON) vira
``nao_entendi`` e **não executa nada**. Toda execução pede a confirmação explícita do usuário, mostrando a função e os parâmetros em português
(``descrever``), e vai para o log.

Ações que o professor poderia pedir mas que o programa **não tem hoje** (e por isso não estão no registro): misturar a ordem dos exercícios ao acaso,
renumerar à mão e escolher o modelo de prova por nome do tipo de prova (o modelo é um arquivo Word ou um da biblioteca da janela).
~~~~

*comentário, linha 25*

~~~~text
As opções dos controles da janela (``gui_model.COLUMN_CHOICES`` e ``MATH_CHOICES``); ``tests/unit/test_interprete.py`` confere que são as mesmas.
~~~~

### `Param`

*comentário no fim da linha, linha 33*

~~~~text
"texto", "inteiro", "booleano" ou "opcao"
~~~~

### `Funcao`

*comentário no fim da linha, linha 43*

~~~~text
curta, em português: é o que o modelo lê para escolher
~~~~

*comentário no fim da linha, linha 45*

~~~~text
o molde da confirmação ("Selecionar tudo"), com os parâmetros entre chaves
~~~~

### `Chamada`

*docstring, linha 95*

~~~~text
Uma chamada validada: ``funcao`` está em ``REGISTRO`` e ``parametros`` tem exatamente os parâmetros dela, no tipo certo. ``nao_entendi`` não
tem parâmetros e não executa nada.
~~~~

### `validar`

*docstring, linha 124*

~~~~text
A saída do intérprete (o JSON, como texto ou já lido) como ``Chamada``. Qualquer coisa fora do esquema é ``nao_entendi``: o JSON tem
exatamente ``funcao`` e ``parametros``; a função está no registro; os parâmetros são exatamente os dela, cada um do tipo e dentro dos limites.
~~~~

### `descrever`

*docstring, linha 148*

~~~~text
A chamada em português, para o usuário confirmar: "Marcar todos os exercícios", "Desmarcar os exercícios de 3 a 5 do arquivo 1".
~~~~

### `Interpreter.interpretar`

*docstring, linha 167*

~~~~text
O JSON ``{"funcao", "parametros"}`` (como texto ou dicionário) do pedido; ``validar`` decide se vale.
~~~~

### `NullInterpreter`

*docstring, linha 171*

~~~~text
O padrão: não entende nada (``nao_entendi``) e, portanto, não faz nada.
~~~~

### `FakeInterpreter`

*docstring, linha 178*

~~~~text
Para testes: uma tabela de frases (comparadas sem diferenciar maiúsculas e espaços nas pontas) para a saída que o modelo daria. O que não
está na tabela é ``nao_entendi``.
~~~~

### `Execucao`

*comentário no fim da linha, linha 193*

~~~~text
por que não executou: "não entendi", "o usuário recusou" ou o erro
~~~~

### `interpretar`

*docstring, linha 197*

~~~~text
O pedido já validado. Um intérprete que falha, ou que devolve algo fora do esquema, é ``nao_entendi``.
~~~~

### `executar`

*docstring, linha 207*

~~~~text
Executa a chamada no controlador da janela **só** se ela foi entendida e o usuário confirmou (``confirmar`` recebe a descrição em português).
Tudo, executado ou não, vai para o log e para ``historico``.
~~~~

## `pipeline/json_export.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Serialização do ``ExerciseDocument`` em JSON, para inspeção manual.

As funções de conversão são explícitas (em vez de ``dataclasses.asdict``
com um encoder customizado) para manter o mapeamento fácil de ler e
explicar.
~~~~

### `_block_to_dict`

*docstring, linha 41*

~~~~text
Serializa um bloco, com ``type`` como discriminador.

Um tipo de bloco sem serialização definida é um erro, não algo a
ser omitido: descartá-lo em silêncio perderia conteúdo.
~~~~

*comentário, linha 60*

~~~~text
Os bytes não ficam aqui: ``image`` é a chave da imagem física em
``images``, no nível do documento, para que a mesma figura
referenciada de vários pontos não seja repetida. As dimensões são
as de exibição desta ocorrência, em EMU.
~~~~

*comentário, linha 75*

~~~~text
Não é texto: o XML (Office MathML) vai como está, para ser
reinjetado por quem gerar a saída.
~~~~

### `_discarded_to_dict`

*docstring, linha 86*

~~~~text
Um elemento repetido de página retirado do texto: o tipo, a contagem,
a forma normalizada com um exemplo exato (ou a chave da imagem) e a
página de cada ocorrência.
~~~~

*comentário no fim da linha, linha 94*

~~~~text
uma cópia de texto retirada (``pdf_duplicates``): o texto, como exemplo
~~~~

### `_region_to_dict`

*docstring, linha 103*

~~~~text
Uma região recortada de um PDF: o tipo, o modo, onde estava, o texto
extraído dela (zero perda) e a imagem. ``latex`` é o ponto de extensão
para uma camada futura de reconhecimento: ``null`` nesta versão.
~~~~

*comentário no fim da linha, linha 121*

~~~~text
só a fração empilhada: as outras regiões seguem como sempre
~~~~

### `_image_to_dict`

*docstring, linha 129*

~~~~text
Uma imagem física, com os bytes embutidos em base64.

A representação intermediária é autocontida, como já é para as equações
(o XML vai inline): o JSON não referencia arquivos externos. A chave do
dicionário é o nome da parte, então ele não se repete aqui dentro.
~~~~

### `_section_to_dict`

*docstring, linha 152*

~~~~text
Um título de seção, com o texto de abertura que vem depois dele. ``kind`` é o
tipo de exercício que o título abre (``statement``, ``solution``) ou ``null``.
~~~~

### `_exercise_to_dict`

*comentário, linha 184*

~~~~text
enunciado, solução ou indefinido (só PDF distingue; o resto é sempre
"statement"). O JSON traz todos: quem exclui é a seleção.
~~~~

### `document_to_dict`

*comentário, linha 202*

~~~~text
Os títulos de seção (só PDF) que saíram do texto dos exercícios, na ordem.
~~~~

*comentário, linha 206*

~~~~text
Regiões recortadas de um PDF (fórmulas, figuras), por identificador; um
bloco aponta para a dele em "region". TXT e DOCX: vazio.
~~~~

*comentário, linha 209*

~~~~text
Por último: os dados em base64 são longos, e deixá-los no fim
mantém o começo do arquivo legível para inspeção manual.
~~~~

## `pipeline/llm.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Backend de inferência do modelo de linguagem local (só a interface e um esqueleto: nenhum modelo vem com o programa).

O modelo tem dois papéis, e nos dois **só escolhe** dentre um conjunto fechado, com a saída presa por uma gramática (GBNF) ou por um esquema JSON,
temperatura 0: ``LLMArbiter`` (o rótulo de um bloco, ``pipeline/arbitro.py``) e ``LLMInterpreter`` (uma função do registro, ``pipeline/interprete.py``).
Ele nunca gera, resume nem reescreve o texto de um exercício.

Falha segura: se o modelo ou o programa de inferência não existem, ``criar_backend`` devolve ``None`` com um aviso discreto no log e o programa
funciona exatamente como sem modelo. Um backend que falha no meio (tempo esgotado, saída vazia) levanta ``BackendIndisponivel``, e o árbitro e o
intérprete tratam isso como "manter" e "nao_entendi".

``LlamaServerBackend`` inicia o ``llama-server`` como processo filho, **só em 127.0.0.1** (nenhuma rede externa), pergunta por ``/completion`` com
temperatura 0 e uma gramática que prende a saída aos rótulos permitidos, e encerra **somente o filho que ele iniciou** (guarda o processo e o PID; nunca procura nem mata outro processo).

``LlamaCppBackend`` chama o ``llama-cli`` do llama.cpp por subprocesso (as duas opções de empacotamento estão em ``docs/llm-empacotamento.md``). Os
argumentos seguem a linha de comando do llama.cpp (``-m``, ``-p``, ``--temp``, ``-n``, ``--grammar`` e ``--json-schema``) e **não foram executados** nesta
versão (não há binário nem modelo): a rodada de integração confere os nomes dos argumentos contra a versão escolhida.
~~~~

*comentário, linha 131*

~~~~text
--- llama-server (127.0.0.1) -----------------------------------------------------------------------------------------------------------------
~~~~

*comentário no fim da linha, linha 134*

~~~~text
Windows: o processo filho não abre uma janela de console (0 nos outros sistemas)
~~~~

*comentário no fim da linha, linha 135*

~~~~text
depois de tantas falhas seguidas o assistente é dado como fora do ar e não se pergunta mais nada no documento
~~~~

*comentário, linha 416*

~~~~text
--- o árbitro e o intérprete sobre um backend ----------------------------------------------------------------------------------------------------
~~~~

### `BackendIndisponivel`

*docstring, linha 45*

~~~~text
O modelo ou o programa de inferência não está disponível ou falhou: quem chamou segue sem o modelo.
~~~~

### `LLMBackend.gerar_restrito`

*docstring, linha 53*

~~~~text
A resposta do modelo, presa a ``opcoes`` (uma delas, exatamente), a ``gramatica`` (GBNF) ou a ``esquema_json``.
~~~~

### `gramatica_de_opcoes`

*docstring, linha 57*

~~~~text
A gramática GBNF em que a única resposta possível é uma das ``opcoes``.
~~~~

### `FakeBackend`

*docstring, linha 64*

~~~~text
Para testes: responde pela função ``resposta(prompt, opcoes)`` ou por uma lista de respostas em ordem. Guarda o que recebeu em ``chamadas``.
~~~~

### `LlamaCppConfig`

*comentário no fim da linha, linha 83*

~~~~text
o caminho do llama-cli (ou do llama-completion)
~~~~

### `LlamaCppBackend`

*docstring, linha 92*

~~~~text
Chama o llama.cpp por subprocesso, com a saída presa por gramática ou esquema, temperatura 0 e tempo limite.
~~~~

### `LlamaServerConfig`

*comentário no fim da linha, linha 143*

~~~~text
segundos até o servidor ficar pronto (carregar o modelo)
~~~~

*comentário no fim da linha, linha 146*

~~~~text
quantas alternativas por token o servidor devolve (a escolhida entra sempre)
~~~~

*comentário no fim da linha, linha 149*

~~~~text
só para testes: o comando completo, no lugar do montado a partir de ``binario`` e ``modelo``
~~~~

*comentário no fim da linha, linha 150*

~~~~text
o comando do servidor como modelo (``PROVARQ_LLAMA_SERVER``): ver ``expandir_comando``; no lugar de ``binario``
~~~~

### `caminho_wsl`

*docstring, linha 154*

~~~~text
``<DADOS>\modelos\x.gguf`` como o WSL o vê: ``/mnt/c/TCC/modelos/x.gguf`` (um caminho que já é de Linux fica como está).
~~~~

### `expandir_comando`

*docstring, linha 163*

~~~~text
O comando do servidor a partir do modelo de comando (``PROVARQ_LLAMA_SERVER``, por exemplo
``wsl.exe -d Ubuntu-22.04 -- /home/u/llama.cpp/build/bin/llama-server -m {modelo_wsl} --host 127.0.0.1 --port {porta} -c {contexto} -t {threads} --parallel 1``):
uma palavra por argumento (aspas agrupam; **use / nos caminhos**, as barras invertidas são trocadas), e ``{modelo}``, ``{modelo_wsl}``, ``{porta}``, ``{threads}``
e ``{contexto}`` substituídos. O comando precisa fixar ``--host 127.0.0.1``: qualquer outro, ou nenhum, é recusado (nenhuma rede externa).
~~~~

### `prefixo_decisivo`

*docstring, linha 189*

~~~~text
O tamanho do menor começo de ``rotulo`` que nenhuma outra opção tem: a partir dele a gramática só tem um caminho e o resto do rótulo é forçado.
~~~~

### `_token_e_probabilidade`

*docstring, linha 199*

~~~~text
(texto, probabilidade) do token escolhido de uma entrada de ``completion_probabilities``, nos dois formatos do llama-server: o antigo
(``content`` e ``probs`` com ``tok_str`` e ``prob``) e o novo (``token`` e ``logprob``, ou ``prob`` quando o servidor devolve as probabilidades pós-amostragem).
~~~~

### `confianca_da_decisao`

*docstring, linha 217*

~~~~text
A confiança do modelo no rótulo escolhido: o **produto das probabilidades dos tokens que decidem** (os que cobrem o menor começo do rótulo que
nenhuma outra opção tem, ``prefixo_decisivo``). Os tokens depois disso são forçados pela gramática e não entram (não se penaliza o modelo por
completar "exercicio" depois do "exe"). ``None`` se o servidor não devolveu as probabilidades ou não dá para casá-las com o rótulo: sem confiança, a troca não passa do limiar.
~~~~

*comentário no fim da linha, linha 234*

~~~~text
os tokens acabaram antes de cobrir o trecho decisivo
~~~~

### `LlamaServerBackend`

*docstring, linha 239*

~~~~text
O ``llama-server`` como processo filho em 127.0.0.1. Inicia na primeira pergunta, espera ficar pronto (``/health``) até ``timeout_inicio`` e
pergunta por ``/completion`` (temperatura 0, ``grammar`` com os rótulos permitidos, ``n_probs`` para a confiança). Qualquer falha (não iniciou,
tempo esgotado, JSON inválido, processo morto, rótulo fora do permitido) levanta ``BackendIndisponivel``, que o árbitro trata como ``manter``.
``encerrar`` termina **só** o processo que este objeto iniciou (guardado em ``_processo``, com o ``pid``); ele também é chamado ao sair do programa.
~~~~

### `LlamaServerBackend.__init__`

*comentário no fim da linha, linha 248*

~~~~text
segundos que o servidor levou para ficar pronto (só depois da 1ª consulta; ``None`` antes)
~~~~

### `LlamaServerBackend.disponivel`

*comentário no fim da linha, linha 259*

~~~~text
o servidor do comando (um .exe, o wsl.exe...) só se confere ao iniciar
~~~~

### `LlamaServerBackend.iniciar`

*docstring, linha 277*

~~~~text
Inicia o servidor e espera ficar pronto. Uma falha de início fica registrada: as perguntas seguintes falham logo, sem tentar de novo.
~~~~

*comentário no fim da linha, linha 293*

~~~~text
a janela do programa roda sem console: o servidor também não abre um
~~~~

*comentário no fim da linha, linha 313*

~~~~text
ainda carregando (503) ou sem ouvir; tenta de novo
~~~~

### `LlamaServerBackend.encerrar`

*docstring, linha 323*

~~~~text
Termina o processo filho que este objeto iniciou (e só ele); não faz nada se não há.
~~~~

### `LlamaServerBackend._completar`

*docstring, linha 344*

~~~~text
``POST /completion`` e a resposta já lida. Qualquer falha (rede, tempo, JSON, campo ausente) é ``BackendIndisponivel``.
~~~~

### `LlamaServerBackend.pontuar_candidatos`

*docstring, linha 359*

~~~~text
A log-verossimilhança de cada candidato dado o prompt, **antes da gramática**: uma pergunta por candidato com a gramática de um só (o servidor força os tokens dele e devolve o ``logprob`` de cada um na
distribuição completa do modelo; o token final de fim de resposta fica de fora). Com ``cache_prompt`` o prompt só é lido uma vez. É a base da confiança **renormalizada sobre os candidatos**
(``softmax`` destes valores), que a medição compara com a confiança de ``confianca_da_decisao``. Um candidato que o servidor não consegue pontuar fica de fora do resultado.
~~~~

### `criar_backend`

*docstring, linha 405*

~~~~text
O backend do llama.cpp se há configuração e os arquivos existem; senão ``None`` (com um aviso discreto) e o programa segue como sempre.
~~~~

### `LLMArbiter`

*docstring, linha 420*

~~~~text
O árbitro sobre um backend. O prompt é o do treino (``pipeline/prompt_arbitro.py``: o bloco, 2 de contexto de cada lado e os papéis candidatos do ponto de decisão) e a resposta
é um dos **papéis** candidatos, presa por gramática; ``rotulo_do_papel`` a traduz de volta para o rótulo do parser (o papel do rótulo atual quer dizer "manter"). A confiança é a do backend
(``ultima_confianca``, ver ``LlamaServerBackend``); sem ela, 0, e a troca não passa do limiar (o padrão seguro). Uma falha do backend vira ``manter`` com o motivo em ``Decisao.aviso``
(a leitura o registra); depois de ``FALHAS_SEGUIDAS`` falhas seguidas o assistente é dado como fora do ar e o resto do documento nem é perguntado.
~~~~

### `LLMArbiter.__init__`

*comentário no fim da linha, linha 427*

~~~~text
também pontua cada candidato (``pontuar_candidatos``) para a confiança renormalizada: mais lento, só para a medição
~~~~

*comentário no fim da linha, linha 430*

~~~~text
cada resposta (papel, rótulo, as duas confianças, o tempo e o exemplo), para a medição reaplicar limiares sem perguntar de novo
~~~~

### `LLMArbiter.decidir`

*comentário no fim da linha, linha 444*

~~~~text
só a pergunta (a pontuação dos candidatos, abaixo, existe só na medição)
~~~~

### `esquema_do_interprete`

*docstring, linha 468*

~~~~text
O esquema JSON da saída do intérprete: ``funcao`` é uma do registro (ou ``nao_entendi``) e ``parametros`` é um objeto.
~~~~

### `LLMInterpreter`

*docstring, linha 490*

~~~~text
O intérprete sobre um backend: a saída (JSON preso ao esquema) vai para ``interprete.validar``, que decide se vale.
~~~~

## `pipeline/messages.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Mensagens para o usuário, compartilhadas pela CLI e pela interface gráfica.

O que o usuário lê quando algo dá errado não pertence a nenhuma das duas
interfaces: é o mesmo texto, e escrevê-lo em dois lugares os faria divergir.
Aqui ficam a dica sobre numeração automática do Word, a tradução das falhas
de ``run_file`` em mensagens legíveis (``friendly_message``) e a das falhas
ao gravar um arquivo de saída (``write_failure_message``) — JSON, DOCX ou
PDF, pela CLI ou pela interface gráfica.
~~~~

*comentário, linha 20*

~~~~text
Um DOCX sem nenhum exercício reconhecido costuma ser uma prova cujas
questões usam a numeração automática do Word: o número não faz parte do
texto do parágrafo, então nenhum marcador é encontrado. Hoje o leitor reconstrói a numeração comum
(``extraction/docx_numbering.py``); a dica fica para a que ele não lê.
~~~~

*comentário, linha 30*

~~~~text
As falhas que ``run_file`` levanta por motivos de uso (formato, dependência
ausente, arquivo inválido ou ilegível). A CLI trata só estas; qualquer outra
é um bug e continua propagando.
~~~~

*comentário, linha 55*

~~~~text
As imagens decorativas que não são figura (``extraction/pdf_decor.py``): uma frase só por tipo, em todo o documento.
~~~~

### `_page_ranges`

*docstring, linha 63*

~~~~text
As páginas, sem repetição e em ordem, com as seguidas em faixa: "p.1-3, 5".
~~~~

### `discarded_message`

*docstring, linha 94*

~~~~text
Uma linha dizendo o que foi retirado do texto como elemento repetido
de página, com a contagem por tipo e um exemplo — ``None`` se nada foi.
O detalhe (cada texto e a página de cada ocorrência) está no JSON. As
imagens decorativas que não são figura (fundo de página) entram na mesma
linha, numa frase só por tipo, com as páginas.
~~~~

*comentário, linha 108*

~~~~text
Um DOCX: partes do arquivo cujo texto não é lido (cabeçalho, rodapé, notas), sem página.
~~~~

### `friendly_message`

*docstring, linha 128*

~~~~text
Mensagem legível para uma falha ao processar ``path``.

Cobre as falhas esperadas (``EXPECTED_ERRORS``) e, para uma interface que
não pode fechar por causa de um erro, também as inesperadas: essas trazem
o tipo da exceção para que o problema possa ser reportado.
~~~~

*comentário, linha 135*

~~~~text
Já trazem a mensagem pronta; o ImportError de um DOCX ou PDF sem a
biblioteca opcional inclui a instrução de instalação do extra
("docx" ou "pdfin").
~~~~

### `write_failure_message`

*docstring, linha 163*

~~~~text
Mensagem legível para uma falha ao **gravar** em ``path``.

Contraparte de ``friendly_message``, que fala de leitura. As duas
interfaces gravam os mesmos tipos de saída (JSON e DOCX) e erram pelos
mesmos motivos: diretório inexistente, permissão, disco cheio, ou a
biblioteca opcional ausente na hora de escrever um DOCX.

O PDF entra pelos mesmos dois ramos, sem tipo novo aqui: o conversor
ausente é um ``ImportError`` (``PdfExportUnavailable``, como o
``python-docx`` ausente) e uma conversão que falha é um ``OSError``
(``PdfExportError``, uma falha ao gravar).
~~~~

*comentário, linha 176*

~~~~text
Já traz a instrução de instalação do extra "docx", ou o que fazer sem o
conversor do PDF.
~~~~

## `pipeline/model.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Modelo de prova por documento: a ponte entre o que acha as questões de exemplo (o extrator
e o parser de DOCX do projeto) e a saída (``output/model_docx.py``).

O usuário dá um .docx (ou .dotx) de modelo de prova — cabeçalho, rodapé, margens, bordas de
página, estilos — e a saída é esse documento, duplicado, com as questões inseridas. Aqui ficam:

- ``plan_model``: o fluxo de quatro estados (``explicit_marker``, ``auto_detected``,
  ``needs_user_mark``, ``needs_explicit_marker``) sobre um modelo, **sem alterar nada**: devolve
  um ``ModelPlan``, que a GUI vai reutilizar (estado, modo, candidatos, blocos removidos,
  avisos e a mensagem pronta);
- ``ModelSource``: o modelo como o gerador o consome (``write_docx(..., model=source)``); abre
  o arquivo a cada gravação, preenche os campos, resolve o ponto de inserção e, nos estados
  que dependem do professor, levanta ``ModelNeedsInput`` **antes de modificar qualquer coisa**;
- ``inspect_model`` e ``list_model_blocks``: só leitura.
~~~~

### `ModelNeedsInput`

*docstring, linha 72*

~~~~text
O modelo precisa de uma ação do professor (``needs_user_mark`` ou
``needs_explicit_marker``, sem marcação válida). Nada foi modificado; ``plan`` traz o
estado, os candidatos e a mensagem.
~~~~

### `scan_examples`

*docstring, linha 82*

~~~~text
As questões de exemplo do modelo, pelo extrator e pelo parser de DOCX do projeto: para cada
uma, o bloco do corpo do parágrafo que a abre e os dos parágrafos das alternativas. Só os
parágrafos de nível superior do corpo (``top_level_only``: sem tabelas nem caixas de texto, que
não se casam um a um com os blocos do corpo).
~~~~

*comentário no fim da linha, linha 91*

~~~~text
um .dotx vira .docx: o extrator só lê documentos
~~~~

*comentário no fim da linha, linha 97*

~~~~text
os dois percursos discordam: sem exemplos, em vez de errar o lugar
~~~~

### `plan_model`

*docstring, linha 114*

~~~~text
O estado do modelo e onde as questões entrariam, sem alterar o arquivo.
~~~~

### `ModelSource`

*docstring, linha 122*

~~~~text
Um modelo de prova pronto para o gerador (``write_docx(..., model=source)``).

``fields`` são os valores dos campos (``{docente}`` e companhia; ``data`` aceita
``auto``); ``mark`` é a marcação do professor por posição; ``columns`` (1 ou 2), se
dado, vale **só** para a faixa das questões — sem ele, as colunas são as do modelo.
``include_preamble`` leva o texto introdutório do documento original (o preâmbulo, que
com modelo fica de fora por padrão: o modelo tem o dele; o JSON o traz sempre).
``last_result`` guarda o que aconteceu na última gravação (avisos, estilo usado).
~~~~

*comentário no fim da linha, linha 136*

~~~~text
o texto introdutório do original, antes das questões
~~~~

### `ModelInspection`

*docstring, linha 168*

~~~~text
O que ``inspect_model`` descobre, só lendo: o estado e o modo de inserção, os blocos que o
modo automático removeria, os campos por parte do documento, o estilo das questões, as
fontes e a equivalência livre, as características do modelo e os erros.
~~~~

### `inspect_model`

*docstring, linha 197*

~~~~text
Inspeciona o modelo, só leitura. Um erro de abertura não levanta: vai em ``errors``.
~~~~

### `list_model_blocks`

*docstring, linha 225*

~~~~text
Os blocos do corpo do modelo e os parágrafos das células, com os candidatos sugeridos
marcados (os candidatos do professor, ou o que o modo automático ou o marcador trocariam).
Só leitura.
~~~~

## `pipeline/output_paths.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Caminhos de saída: o mesmo arquivo, por qualquer caminho.

Serve à CLI e à janela, para que uma saída nunca sobrescreva a entrada nem o modelo.
~~~~

### `same_file`

*docstring, linha 13*

~~~~text
Os dois caminhos são o mesmo arquivo? Quando os dois existem, vale a identidade do arquivo
(``os.path.samefile``: ``.``/``..``, ligações e maiúsculas no Windows); senão, os caminhos absolutos
normalizados (em minúsculas no Windows), que é o que se pode afirmar de um arquivo que ainda não existe.
~~~~

## `pipeline/pipeline.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Orquestração do pipeline: arquivo (TXT, DOCX ou PDF) -> ExerciseDocument.

Este módulo não conhece regras de regex nem particularidades dos
formatos — apenas conecta extração, segmentação e parsing. É aqui, e só
aqui, que o extrator e o parser de cada formato se encontram: nenhum dos
dois conhece o outro.

- ``run``: TXT -> texto puro -> segmentação/parsing.
- ``run_docx``: DOCX -> parágrafos e runs -> parsing que preserva a
  formatação. Exige a dependência opcional ``python-docx``.
- ``run_pdf``: PDF -> parágrafos remontados, com os elementos repetidos de
  página já retirados e registrados -> a mesma ponte do DOCX
  (``parse_docx_document``, que trabalha sobre ``RichRawDocument`` seja qual
  for a origem). Exige a dependência opcional ``PyMuPDF`` (extra ``pdfin``).
- ``run_file``: despachante; escolhe entre os três pela extensão do
  arquivo (``.txt``, ``.docx`` ou ``.pdf``).
~~~~

### `_note_invalid_in_preamble`

*docstring, linha 37*

~~~~text
O preâmbulo não tem confiança: só o aviso (os dos exercícios estão em ``parse_exercises``).
~~~~

### `run`

*docstring, linha 46*

~~~~text
Executa o pipeline completo sobre um arquivo TXT.
~~~~

### `run_docx`

*docstring, linha 62*

~~~~text
Executa o pipeline completo sobre um arquivo DOCX.

Levanta ``ImportError`` (com instrução de instalação) se o
``python-docx`` não estiver instalado.
~~~~

### `run_pdf`

*docstring, linha 82*

~~~~text
Executa o pipeline completo sobre um arquivo PDF.

``arbiter`` (``pipeline/arbitro.py``) escolhe o rótulo dos blocos de confiança média e baixa; sem ele (ou com o ``NullArbiter``) a leitura é a de
sempre. O árbitro só troca rótulos: o texto do documento é o mesmo.

Levanta ``ImportError`` (com instrução de instalação) se o PyMuPDF não
estiver instalado; ``EncryptedPdfError``, ``ScannedPdfError`` ou
``PdfReadError`` (``extraction.pdf``) para um PDF protegido, sem texto
extraível ou inválido.
~~~~

### `document_from_rich`

*docstring, linha 99*

~~~~text
O ``ExerciseDocument`` de um PDF já extraído (``run_pdf`` sem a extração: a medição lê o PDF uma vez e roda vários árbitros).
~~~~

### `UnsupportedFormatError`

*docstring, linha 124*

~~~~text
A extensão do arquivo não corresponde a nenhum pipeline.
~~~~

### `run_file`

*docstring, linha 137*

~~~~text
Executa o pipeline do formato indicado pela extensão do arquivo.

``.txt`` segue por ``run``, ``.docx`` por ``run_docx`` e ``.pdf`` por
``run_pdf``; só a última extensão conta ("prova.pdf.pdf" é PDF); ela é
comparada sem diferenciar maiúsculas de minúsculas. Qualquer outra
levanta ``UnsupportedFormatError`` antes de o arquivo ser lido — o
conteúdo nunca é inspecionado para adivinhar o formato.
~~~~

*comentário, linha 152*

~~~~text
o árbitro só existe para PDF (TXT e DOCX não têm título lido pela fonte)
~~~~

## `pipeline/prompt_arbitro.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
O prompt do árbitro de blocos, **idêntico ao do treino** (formato v1 de ``<DADOS>\modelos\formato_prompt.py``: texto e contexto, sem atributos de layout), e o mapa entre os rótulos do parser e os 17 papéis do GT.

O modelo (Qwen2.5-1.5B + QLoRA, GGUF) recebe o bloco alvo, 2 blocos antes e 2 depois (cada um truncado a 280 caracteres, mantendo início e fim) e uma lista de 2 a 5 **candidatos** (papéis do GT), e responde só o nome de um deles; a
saída é presa por uma gramática GBNF. Os candidatos de cada ponto de decisão do parser (``pipeline/arbitro.PONTOS``) estão em ``CANDIDATOS``: um papel por rótulo permitido (e, no título recusado, os dois papéis de cabeçalho). O papel que o modelo
responde volta ao rótulo do parser por ``rotulo_do_papel``. **O texto nunca sai do modelo**: só o nome do papel.

As funções ``truncar``, ``montar_exemplo``, ``montar_usuario``, ``montar_prompt`` e ``gramatica_gbnf`` são o espelho de ``formato_prompt.py``; ``tests/unit/test_prompt_arbitro.py`` confere os 20 prompts de referência byte a byte.
Os blocos do parser (parágrafos da leitura de PDF, sem cabeçalho e rodapé) não são os blocos do GT sintético: é uma diferença de domínio a medir, não a corrigir aqui.
~~~~

*comentário, linha 68*

~~~~text
O mapa explícito: por ponto de decisão do parser, (papel do GT, rótulo do parser) na ordem em que os candidatos vão no prompt. Um papel por rótulo, exceto no título recusado
(``cover`` e ``header`` valem os dois "preambulo": o texto de capa ou de cabeçalho, que não abre seção). ``passo_de_teoria`` não tem papel no GT sintético: um passo numerado de
uma explicação é texto de corpo (``section_body``).
~~~~

### `truncar`

*docstring, linha 27*

~~~~text
Texto de cada bloco (alvo e contexto): espaços colapsados; se tem mais de ``n`` caracteres, mantém início e fim.
~~~~

### `montar_exemplo`

*docstring, linha 37*

~~~~text
``antes``: [bloco[-2], bloco[-1]]; ``depois``: [bloco[+1], bloco[+2]] (``None`` se não existir); ``candidatos``: 2 a 5 papéis (a ordem faz parte do prompt).
~~~~

### `montar_prompt`

*docstring, linha 55*

~~~~text
O prompt completo (template de chat do Qwen2.5 com system), terminando no começo da resposta do assistente. Vai como texto cru para o ``/completion``.
~~~~

### `gramatica_gbnf`

*docstring, linha 63*

~~~~text
Restringe a saída a exatamente um dos candidatos.
~~~~

### `rotulo_do_papel`

*docstring, linha 84*

~~~~text
O rótulo do parser que o papel respondido quer dizer neste ponto, ou ``None`` se o papel não é candidato dele.
~~~~

### `papel_do_rotulo`

*docstring, linha 90*

~~~~text
O primeiro papel candidato que quer dizer o rótulo do parser (o papel "atual" do bloco).
~~~~

### `exemplo_do_pedido`

*docstring, linha 102*

~~~~text
O exemplo do prompt para um pedido do árbitro: o bloco (parágrafo) do alvo, os 2 de antes e os 2 de depois e os candidatos do ponto de decisão.
~~~~

### `prompt_do_pedido`

*docstring, linha 108*

~~~~text
(o prompt, os papéis candidatos) de um pedido.
~~~~

## `pipeline/third_party.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Avisos de terceiros: o que acompanha o programa, nas duas versões.

Uma fonte só. O pacote em pasta (onedir) grava este texto em
``THIRD_PARTY_NOTICES.txt``, ao lado do executável (``packaging/build.py``),
junto com ``LICENSE-AGPL-3.0.txt``. O arquivo único (onefile) não leva
arquivo nenhum ao lado: ``ExerciseFormatter.exe --licenses`` imprime este
texto e, depois, o da AGPL v3 (``agpl_3_0.TEXT``).

O programa em si é AGPL-3.0-or-later (``LICENSE`` na raiz do projeto, o
mesmo texto de ``agpl_3_0.TEXT``). ``PROJECT_SOURCE_URL`` é o endereço público
do código-fonte dele, que a AGPL — a do programa e a do PyMuPDF/MuPDF —
exige oferecer a quem recebe o executável.
~~~~

*comentário, linha 215*

~~~~text
--- os componentes que entram no pacote ----------------------------------------------------------------
~~~~

*comentário, linha 217*

~~~~text
Uma lista só, conferida por ``tests/unit/test_third_party.py``: toda distribuição Python instalada no
ambiente de build tem de estar aqui ou em ``DEV_ONLY`` (com o motivo), e a versão e o texto de cada uma
têm de ser os dos arquivos instalados. Os textos vêm de ``third_party_texts`` (gerados dos arquivos
instalados por ``packaging/gen_third_party_texts.py``).
~~~~

*comentário, linha 288*

~~~~text
O que está instalado no ambiente de build e **não** entra no pacote, com o motivo. Qualquer outra
distribuição instalada sem entrada acima faz o teste falhar: é o que impede o esquecimento.
~~~~

### `Component`

*comentário no fim da linha, linha 226*

~~~~text
o nome da distribuição Python instalada; ``None`` para o que não é uma
~~~~

*comentário no fim da linha, linha 228*

~~~~text
o identificador da licença, como nos metadados
~~~~

*comentário no fim da linha, linha 229*

~~~~text
o aviso de copyright exigido (um trecho que também está no texto da licença)
~~~~

*comentário no fim da linha, linha 230*

~~~~text
as chaves de ``third_party_texts.TEXTS`` (vazio: o texto está acima)
~~~~

### `full_text`

*docstring, linha 361*

~~~~text
Os avisos seguidos do texto integral da AGPL v3 — o que
``--licenses`` imprime.
~~~~

## `pipeline/third_party_texts.py`

### `(módulo)`

*docstring, linha 1*

~~~~text
Textos de licença de terceiros, copiados dos arquivos instalados no ambiente de build.

GERADO por ``packaging/gen_third_party_texts.py`` — não edite à mão. Cada texto é o do arquivo de licença da
distribuição instalada (ou da instalação do Python, para o próprio Python e o que ele incorpora). O teste
``tests/unit/test_third_party_texts.py`` confere que continuam iguais aos instalados.
~~~~
