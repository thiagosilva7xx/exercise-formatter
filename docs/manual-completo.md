# Provarq: manual completo

> Este é o manual completo, que antes era o `README.md` (164 KB). O `README.md` agora é uma página curta e o diário de mudanças está em `CHANGELOG.md`. Os comentários do código e dos testes que dizem "README" (por exemplo, "README, seção Recortes de região") se referem **a este manual**.

Projeto de TCC. Pipeline que recebe documentos contendo listas de
exercícios e extrai sua estrutura (enunciado, alternativas, tipo),
gerando uma representação intermediária independente de formato de
entrada e de saída.

**O sistema não resolve exercícios, não corrige gramática/ortografia
e não altera o conteúdo original.**

**Beta (1.0.0b1).** Lê PDF com texto selecionável (não escaneado), DOCX e TXT.
Confira sempre o resultado: a confiança e os avisos indicam o que revisar.
Limitações conhecidas: `docs/limitacoes-conhecidas.md`.

Esta versão cobre: **arquivo TXT → JSON de inspeção** (biblioteca e
linha de comando) e **arquivo DOCX → JSON de inspeção** (biblioteca e
linha de comando; o DOCX exige a dependência opcional `python-docx`) e
**arquivo PDF → JSON de inspeção** (exige a dependência opcional
`PyMuPDF`, licença AGPL v3 — ver "Leitura de PDF"), além de uma
**interface gráfica** (Tkinter) para carregar uma prova, ver os exercícios
identificados e exportar o JSON.

O caminho de volta — **representação intermediária → DOCX novo**
(`output/docx_writer.py`) — reorganiza a prova num documento Word, com a
numeração e os rótulos padronizados, as equações e as imagens no lugar.
Está disponível como biblioteca, na linha de comando (`--output-docx`) e
na interface gráfica (**Exportar Word…**). Na interface gráfica e na
biblioteca, a prova pode ser **montada** com exercícios de vários arquivos:
escolhe-se quais entram e em que ordem.

O mesmo Word pode sair como **PDF** (`--output-pdf`, **Exportar PDF…**): é o
`.docx` do gerador convertido pelo LibreOffice, sem janela. Só o **pacote em
pasta (onedir)** traz o conversor embutido; o arquivo único (onefile) tem PDF
desabilitado e a interface diz por quê (ver "Exportação em PDF").

> **O arquivo único (onefile) não é suportado nesta versão.** O pacote que se
> distribui e se testa é o onedir. O `.spec` e `python packaging/build.py onefile`
> continuam no repositório, mas não são construídos nem testados no fluxo de
> entrega; as menções ao onefile abaixo descrevem esse build, não uma entrega.

## Arquitetura

```
Documento TXT
   → extraction.extract_txt        (texto bruto)
   → parsing.segment_exercises     (blocos por exercício)
   → parsing.extract_preamble      (texto antes do 1º exercício)
   → parsing.parse_exercises       (enunciado, alternativas, confiança)
   → domain.ExerciseDocument       (representação intermediária)
   → pipeline.json_export.to_json  (saída para inspeção)

Documento DOCX
   → extraction.docx.DocxExtractor (parágrafos e runs, com negrito/itálico/tachado
                                    e sobrescrito/subscrito)
   → parsing.docx_parser           (mesmo segmentador/parser do TXT, sobre o
                                    texto do documento; devolve a formatação
                                    aos blocos de cada enunciado/alternativa)
   → domain.ExerciseDocument       (a mesma representação intermediária)
   → pipeline.json_export.to_json  (a mesma saída)

Documento PDF
   → extraction.pdf.PdfExtractor   (recusa PDF protegido ou escaneado; blocos na
                                    ordem nativa; retira e registra cabeçalho,
                                    rodapé, número de página e imagem decorativa
                                    — pdf_page_elements; remonta o parágrafo —
                                    pdf_reflow; negrito/itálico e fórmula pela
                                    fonte; imagem com a máscara de transparência;
                                    recorta fórmulas e figuras vetoriais da
                                    página — pdf_regions)
   → parsing.docx_parser           (a mesma ponte do DOCX)
   → domain.ExerciseDocument       (a mesma representação, com ``discarded``
                                    e ``regions``)
   → pipeline.json_export.to_json  (a mesma saída)

Documento novo (saída)
   domain.ExerciseDocument
   → output.docx_writer.write_docx (DOCX novo: renumerado, padronizado,
                                    com as equações e imagens de volta)

Prova montada (saída, vários documentos)
   [ExamItem(documento de origem, exercício), ...] na ordem final
   → output.docx_writer.write_exam (o mesmo DOCX; write_docx é o caso de
                                    um documento só)

PDF (saída, a mesma prova)
   o .docx acima
   → output.pdf_writer.write_pdf / write_exam_pdf
                                   (soffice --headless --convert-to pdf, com um
                                    perfil isolado; o PDF é o Word convertido)
```

Camadas (`src/exercise_formatter/`):

- **`domain/`** — modelo de dados puro (`Exercise`, `Statement`,
  `Alternative`, `Block`, `TextBlock`, `ExerciseDocument`, etc.). Não
  depende de nenhuma outra camada.
- **`extraction/`** — converte um documento de origem no material bruto
  para o parsing. `txt_extractor.py` devolve texto puro (`RawDocument`);
  `docx.py` devolve a estrutura física com formatação
  (`RichRawDocument`) e depende do extra opcional `docx`; `pdf.py` também
  devolve um `RichRawDocument`, depende do extra `pdfin` e tem duas etapas
  nomeadas em módulos próprios: `pdf_page_elements.py` (elementos repetidos
  de página), `pdf_reflow.py` (remontagem de parágrafo) e `pdf_regions.py`
  (a geometria das regiões de fórmula e de figura, sem PyMuPDF). Não importa nada
  de `parsing/` (verificado em `tests/unit/test_extraction_architecture.py`).
- **`patterns.py`** — os regex de marcador de exercício e de alternativa,
  num módulo neutro, fora de `parsing/` e de `extraction/`: o parser os usa
  para segmentar, e a remontagem de parágrafo do PDF, para não juntar duas
  alternativas numa linha só. Não importa nada do pacote.
- **`parsing/`** — encontra os limites de cada exercício
  (`exercise_segmenter.py`) e interpreta cada bloco em enunciado +
  alternativas (`exercise_parser.py`), usando os regex de
  `patterns.py`. `docx_parser.py` é a ponte para o DOCX — e para o PDF, que
  também chega como `RichRawDocument`: reaproveita esse mesmo segmentador e
  parser e acrescenta a formatação aos blocos.
  Não importa nada de `extraction/`.
- **`pipeline/`** — orquestra as camadas acima (`run` para TXT,
  `run_docx` para DOCX, `run_pdf` para PDF, em `pipeline.py`) e serializa o resultado em
  JSON (`json_export.py`). É o único ponto onde extrator e parser de
  cada formato se encontram. `messages.py` guarda o que o usuário lê
  quando algo dá errado — `friendly_message(erro, caminho)` e a dica
  sobre numeração automática do Word —, compartilhado pela CLI e pela
  interface gráfica para que os textos não divirjam. `third_party.py` (com
  `agpl_3_0.py`) guarda os avisos de terceiros, uma fonte só para o arquivo
  do pacote em pasta e para o `--licenses`.
- **`output/`** — gera um documento a partir da representação
  intermediária. `docx_writer.py` escreve um `.docx` novo (exige o extra
  `docx`). Depende **só de `domain`**, e isso é verificado em
  `tests/unit/test_docx_optional_dependency.py`: um gerador de saída não
  pode depender de como o documento foi lido, ou o mesmo
  `ExerciseDocument` deixaria de valer para qualquer origem.
  `pdf_writer.py` converte esse mesmo `.docx` em PDF pelo LibreOffice: depende
  só de `domain` e do `docx_writer` (irmão), e é o único lugar do projeto que
  lança um processo externo (com tempo limite e sem deixar processo para
  trás), o que também é verificado por análise estática.
- **`cli.py` / `__main__.py`** — linha de comando
  (`python -m exercise_formatter`) sobre o `pipeline` e o `output`:
  interpreta argumentos e traduz falhas de arquivo em mensagens e
  códigos de saída. Não contém lógica de parsing, de serialização nem de
  formatação da saída.
- **`gui.py`, `gui_controller.py`, `gui_config.py`, `gui_dialogs.py`,
  `gui_theme.py`, `gui_tooltip.py`, `gui_selftest.py` e `gui_model.py`** — interface gráfica
  (`python -m exercise_formatter.gui`), também uma camada de entrada
  sobre o `pipeline`, aditiva: a CLI segue como está. `gui.py` é só
  código de eventos do Tkinter, e o que decide (a tabela, o cartão do
  modelo, a marcação, os campos, o "Gerar") está no `gui_controller.py`,
  sem Tkinter; `gui_model.py` é a lógica pura (cor pela
  confiança, texto de cada linha, marcador de equação, a decodificação
  e o redimensionamento das imagens com Pillow, os rótulos do controle de
  colunas, os nomes sugeridos na exportação, o estado dos controles de
  formatação por item, com a cascata, e a sessão com vários arquivos — o
  que entra na prova e em que ordem, no `ExamAssembly`), sem Tkinter e sem nada do
  pacote, para ser testada sem abrir janela — ela devolve **bytes PNG**, e
  só o `gui.py` cria o `PhotoImage`; devolve o **número** de colunas, e só
  o `gui.py` monta o `ExamLayout`. `cli.py` e `gui.py` importam **apenas
  de `pipeline` e de `output`** — as duas pontas do processamento, que não
  expõem extração nem parsing — mais os módulos `gui_*`, e isso é verificado em
  `tests/unit/test_gui_architecture.py`.

## Uso

### Linha de comando

Instalação (uma vez, na raiz do projeto):

```bash
pip install -e .                  # núcleo: só TXT, sem dependências externas
pip install -e ".[docx]"          # com suporte a DOCX (instala python-docx)
pip install -e ".[docx,gui]"      # + interface gráfica (Pillow para as imagens, sv-ttk para o tema)
pip install -e ".[docx,gui,pdfin]"  # + leitura de PDF (PyMuPDF, AGPL v3)
```

As dependências são separadas por uso: `docx` (python-docx) só importa para
ler `.docx`, e `gui` (Pillow e sv-ttk) só para **desenhar as imagens** e o
**tema** da interface gráfica. Quem usa a biblioteca ou a linha de comando
não precisa de nenhuma das duas; a GUI sem o Pillow continua funcionando e
escreve `[imagem]` no lugar da figura, e sem o sv-ttk usa o tema `clam`. O extra `pdfin` (PyMuPDF) só importa para
**ler** um `.pdf` de entrada; o PyMuPDF tem licença dupla, AGPL v3 ou
comercial da Artifex, e este projeto o usa sob a **AGPL v3** (ver "Leitura de
PDF"). Sem ele, TXT e DOCX funcionam normalmente. Outro extra, `pdfcheck`
(pypdf), não tem nada a ver com esse: serve só para **conferir** PDFs gerados — os testes com o LibreOffice de verdade e a
ferramenta de empacotamento —: quem exporta PDF não precisa dele. A exportação
em PDF em si exige o **LibreOffice** (procurado no `PATH`); o pacote em pasta o
traz embutido.

Sem instalar, basta definir `src` no path antes do comando
(`PYTHONPATH=src` no Bash, `$env:PYTHONPATH = "src"` no PowerShell).

```bash
# JSON na saída padrão
python -m exercise_formatter prova.txt
python -m exercise_formatter prova.docx
python -m exercise_formatter prova.pdf

# JSON em arquivo
python -m exercise_formatter prova.txt --output resultado.json
python -m exercise_formatter prova.docx -o resultado.json

# Word reorganizado (renumerado e com as alternativas padronizadas)
python -m exercise_formatter prova.docx --output-docx prova_nova.docx
python -m exercise_formatter prova.docx --output-docx prova_nova.docx --columns 2

# os dois na mesma execução
python -m exercise_formatter prova.docx -o resultado.json --output-docx prova_nova.docx

# PDF (exige o LibreOffice: ver "Exportação em PDF"); combina com as outras saídas
python -m exercise_formatter prova.docx --output-pdf prova_nova.pdf --columns 2
python -m exercise_formatter prova.docx -o r.json --output-docx p.docx --output-pdf p.pdf

# recortes de um PDF (ver "Recortes de região"): como exibir fórmulas e figuras
python -m exercise_formatter roteiro.pdf --output-docx r.docx --math images
python -m exercise_formatter roteiro.pdf --output-docx r.docx --math text --no-figures
```

`--math` (`auto`, padrão: fórmula em destaque como imagem, e a inline como imagem só se o
texto dela não resolveu bem; `text`; `images`) e `--figures`/`--no-figures`
(padrão: figuras como imagem) valem para o `.docx` e o PDF gerados; sem
`--output-docx` nem `--output-pdf`, são erro de uso, como `--columns`.

Comportamento:

- **O formato é escolhido pela extensão** do arquivo, sem diferenciar
  maiúsculas de minúsculas: `.txt` segue pelo pipeline de TXT, `.docx`
  pelo de DOCX e `.pdf` pelo de PDF. Só a última extensão conta
  (`prova.pdf.pdf` é um PDF). O conteúdo nunca é inspecionado para
  adivinhar o formato, e qualquer outra extensão (inclusive nenhuma) é
  recusada — um TXT chamado `prova.md` ou `prova` precisa ser renomeado
  para `.txt`.
- **`.docx` sem o `python-docx` instalado** gera um erro com a
  instrução de instalação (código `1`); o TXT continua funcionando
  normalmente sem a biblioteca. O mesmo vale para **`.pdf` sem o PyMuPDF**
  (extra `pdfin`).
- **Um PDF protegido por senha, sem texto extraível (escaneado) ou
  inválido** é recusado com uma mensagem que diz qual dos três (código `1`).
  Não há OCR.
- **Elementos repetidos de página retirados de um PDF** (cabeçalho, rodapé,
  número de página, imagem decorativa) geram uma linha de aviso na saída de
  erro, com a contagem por tipo e um exemplo; o detalhe vai no JSON, em
  `discarded_page_elements`.
- **Sem nenhuma opção de saída**, o JSON é escrito na saída padrão.
  Erros, avisos e qualquer outra mensagem vão para a saída de erro,
  então a saída padrão pode ser redirecionada ou encadeada sem ruído.
  Pedindo um arquivo — `--output`, `--output-docx` ou os dois — a saída
  padrão fica vazia: quem pede um `.docx` não quer o JSON inteiro
  despejado no terminal (numa prova com imagens são centenas de KB de
  base64).
- **Com `--output`**, o JSON é gravado no arquivo indicado (UTF-8, sem
  BOM), nada é escrito na saída padrão e um resumo
  (`3 exercício(s) gravado(s) em resultado.json`) vai para a saída de
  erro. Um arquivo já existente é sobrescrito; o diretório de destino
  precisa existir. A CLI recusa um `--output` que aponte para o próprio
  arquivo de entrada, para nunca destruir o original.
- O JSON é o de `pipeline.json_export.to_json`, o mesmo da biblioteca:
  a CLI não serializa nada por conta própria, e a saída padrão é
  idêntica, byte a byte, ao arquivo gravado por `--output`.
- **Com `--output-docx`**, a prova reorganizada é gravada no `.docx`
  indicado — os exercícios renumerados a partir de 1 e as alternativas
  padronizadas em `a)`, com as equações e as imagens de volta (ver
  "Geração de um DOCX novo"). É o `write_docx` da biblioteca, sem nada
  por conta própria. **`--columns 1|2`** (padrão `1`) escolhe o número de
  colunas, e só faz sentido acompanhada de `--output-docx`: sozinha, é
  erro de uso (código `2`), e não uma opção ignorada em silêncio. Gerar
  o Word exige o `python-docx` mesmo quando a entrada é um TXT; sem a
  biblioteca, o erro traz a instrução de instalação. **Sem modelo, a
  página é A4 (210 x 297 mm) com margens de 2 cm**, em 1 ou 2 colunas (o
  Word e o PDF); com `--model`, a página é a do modelo.
- **Com `--output-pdf`**, a mesma prova do `--output-docx` sai como PDF (o
  `write_pdf` da biblioteca: o Word do gerador, convertido). `--columns` vale
  para os dois. Na CLI o LibreOffice é procurado no `PATH` e nas pastas de
  instalação padrão (`Program Files\LibreOffice`); sem ele, é erro amigável
  (código `1`), do mesmo modo que o `python-docx` ausente, e **antes** de
  processar qualquer coisa — nem o JSON pedido na mesma execução é gravado. Uma
  conversão que falha, ou que passa de 2 minutos, também é erro `1`.
- **As saídas são independentes**: `--output`, `--output-docx` e
  `--output-pdf` podem sair na mesma execução, e uma não substitui a outra.
  Apontar duas para o mesmo arquivo é erro — uma sobrescreveria a outra. Como o
  `--output`, os outros dois recusam apontar para o próprio arquivo de
  entrada, e `--output-docx` e `--output-pdf` também para o **modelo** (`--model`): o mesmo arquivo por qualquer
  caminho (`.`/`..`, maiúsculas no Windows). Os caminhos de saída são conferidos **antes** de processar.
- Um TXT deve estar em UTF-8 (BOM e quebras de linha CRLF são
  aceitos). Outra codificação (por exemplo Latin-1) gera erro em vez de
  ser convertida em silêncio. Um `.docx` corrompido, vazio ou que na
  verdade é outro formato também gera erro, sem traceback.
- Um arquivo sem nenhum exercício reconhecido não é erro: o JSON sai com
  `exercise_count: 0` e o texto no `preamble`, acompanhado de um aviso
  na saída de erro. Para um **`.docx`** o aviso vem seguido de uma dica,
  já que a causa mais comum é a numeração automática do Word (o número
  não faz parte do texto): `Dica: Se você utilizou a numeração
  automática do Word, a ferramenta não consegue identificá-la.
  Experimente digitar os números manualmente (ex: "1)").` A dica nunca
  aparece para TXT, para um DOCX com exercícios, nem quando a leitura
  falha.
- Prefira `--output` a `>` para gravar em arquivo: ele sempre escreve
  UTF-8 sem BOM, enquanto o redirecionamento depende do shell (o
  PowerShell, por exemplo, acrescenta um BOM).

Códigos de saída:

| Código | Situação |
| --- | --- |
| `0` | sucesso (inclusive documento sem exercícios, com aviso) |
| `1` | arquivo de entrada inexistente, que não é arquivo, ilegível, TXT fora de UTF-8, DOCX inválido ou PDF inválido, protegido por senha ou escaneado; **extensão não suportada**; **`.docx` sem o `python-docx` instalado** (para ler ou para gravar); **`.pdf` sem o PyMuPDF**; falha ao gravar a saída; duas saídas apontando para o mesmo arquivo; **`--output-pdf` sem o LibreOffice**, ou com a conversão falhando |
| `2` | argumentos inválidos (nenhum arquivo, opção desconhecida, `--output` sem valor, mais de um arquivo, `--columns` fora de 1/2 ou sem `--output-docx`/`--output-pdf`) |

```
$ python -m exercise_formatter nao_existe.txt
erro: arquivo não encontrado: nao_existe.txt

$ python -m exercise_formatter prova.odt
erro: formato não suportado: .odt (formatos aceitos: .docx, .pdf, .txt)

$ python -m exercise_formatter digitalizado.pdf
erro: digitalizado.pdf não tem texto extraível (média de 0.0 caractere(s) por página): parece ser um PDF escaneado ou só de imagem. Esta versão não faz reconhecimento óptico de caracteres (OCR); converta o documento para texto antes de processá-lo.

$ python -m exercise_formatter prova.docx      # sem o extra instalado
erro: o suporte a DOCX requer a biblioteca python-docx, que não está instalada. Instale com: pip install "exercise-formatter[docx]" (ou pip install python-docx).

$ python -m exercise_formatter prova.docx --output-pdf p.pdf        # sem o LibreOffice
erro: a exportação em PDF precisa do LibreOffice, que não foi encontrado no PATH nem nas pastas de instalação padrão. Instale o LibreOffice ou coloque o 'soffice' no PATH (a versão em pasta do programa já o traz embutido)
```

As mensagens de erro de uso (código `2`) são as do `argparse` e seguem o
idioma padrão do Python.

### Interface gráfica

```bash
python -m exercise_formatter.gui      # com o pacote instalado, ou com PYTHONPATH=src
```

O Tkinter acompanha o Python no Windows; para abrir um `.docx` é preciso o extra `docx`, e para um
`.pdf`, o extra `pdfin`, como na CLI. O extra `gui` traz o Pillow (as figuras no texto) e o **sv-ttk**
(o tema, licença MIT, ~85 KB); sem eles a janela funciona, só mais simples (tema `clam`, `[imagem]` no
lugar da figura). A interface é toda em português.

A janela tem **quatro áreas, em abas numeradas** (Ctrl+1 a Ctrl+4), uma barra de status com um
indicador de progresso e um painel recolhível de **Avisos** (fontes que faltam, macros do modelo, o
que a leitura de um PDF retirou…). Ctrl+O escolhe um arquivo e Ctrl+G gera; Tab percorre os controles,
e Enter e Esc confirmam e cancelam os diálogos. A janela liga o *DPI awareness* do Windows, redimensiona
e tem um tamanho mínimo; o menu **Exibir → Tema** escolhe automático (segue o Windows), claro ou escuro, e
a escolha é lembrada.

1. **Arquivos.** *Escolher arquivo…* (TXT, DOCX ou PDF; não há arrastar e soltar, que exigiria uma
   dependência a mais) lê o arquivo com o mesmo `run_file` da CLI e o **acrescenta** à sessão; ler de
   novo um arquivo que já está nela o substitui. Vários arquivos formam uma **prova montada**. A tabela
   mostra o que foi lido de cada um e a coluna *Texto introdutório* (clique para incluir ou não o texto
   antes do primeiro exercício); abaixo, o texto introdutório do arquivo selecionado e, num PDF, o que foi
   retirado como elemento repetido de página. Os arquivos recentes ficam na lista (duplo clique reabre).
2. **Exercícios.** Uma linha por exercício, com **Incluir** (clique ou Espaço), arquivo, número, tipo
   (com "(solução)" ou "(indefinido)"), primeira linha, **problemas** (as repetidas viram um resumo) e
   confiança, colorida (verde, amarelo, vermelho). *Marcar tudo*, *Desmarcar tudo* e *Só enunciados*;
   a **ordem de saída** (▲ Subir, ▼ Descer) e o **detalhe** do exercício selecionado, com as figuras
   desenhadas no lugar delas (teto de `MAX_IMAGE_SIDE`, 320 px, sem ampliar). A coluna *Conf.* mostra a
   confiança também por traços (▰▰▰, ▰▰▱, ▰▱▱), que não somem quando a linha é selecionada. Abaixo da tabela,
   a **formatação** que vai para o Word, como na janela anterior: negrito, itálico, tachado, sobrescrito e
   subscrito, só habilitados para o que o item tem (nada é acrescentado). A linha *Manter no exercício
   selecionado* é a ação em lote do exercício inteiro; o painel *Partes e formatação do exercício* lista o
   enunciado e cada alternativa (com o que cada uma mantém) e tem os controles da parte selecionada, mais
   *Aplicar a todas as alternativas* e *Aplicar aos exercícios selecionados* (a mesma parte — o enunciado,
   ou todas as alternativas — de cada exercício selecionado na tabela). A escolha do usuário **vence** o
   estilo do modelo e o padrão: o que o texto tinha e foi retirado sai como um "não" explícito no Word
   (`w:b w:val="0"`, `w:vertAlign baseline`), mesmo que o estilo nomeado do modelo fosse negrito. Passar o
   mouse sobre os controles mostra uma ajuda (`gui_tooltip.py`, em Tk puro); a ajuda fixa da aba Exportar
   continua.
3. **Modelo e campos.** O seletor oferece *Sem modelo*, os modelos da **biblioteca** do usuário e
   *Escolher arquivo…*; *Adicionar à biblioteca…* copia o modelo (o original não é tocado), *Remover da
   biblioteca* apaga só a cópia, *Abrir no Word* abre o modelo. O **cartão de estado** mostra, em
   segundo plano e com cor, um dos quatro estados do núcleo: *Marcador encontrado*, *Posição detectada*
   (com *Ver o que será substituído*), *Falta marcar o lugar* (abre o diálogo **Marcar onde inserir**:
   a lista de blocos do modelo, com ★ nos sugeridos, e *Inserir antes*, *Inserir depois* ou
   *Substituir*, com *até* para uma faixa) e *Falta o marcador* (diálogo com *Abrir o modelo no Word*,
   *Verificar de novo* e *Cancelar*). A marcação fica na sessão e no `config.json`, por modelo (pelo
   hash do arquivo: um modelo que mudou começa do zero). Os **campos** (docente, disciplina, série,
   turma, estudante, cidade, data) só ficam habilitados para o que o modelo contém e são lembrados por
   modelo; a data aceita "usar a data de hoje".
4. **Exportar.** Word, PDF (só com conversor; sem ele a caixa fica desabilitada, com a explicação) e
   JSON; colunas (com modelo, também "As do modelo"), fórmulas e figuras de um PDF, e, com modelo, a
   opção de incluir o texto introdutório do original (fora por padrão). A pasta de saída é a do primeiro
   arquivo, ou a escolhida. *Gerar* usa as **mesmas funções do núcleo que a CLI** (`write_exam`,
   `write_exam_pdf`, com o `ModelSource`) e fica **desabilitado, com o motivo escrito**, enquanto falta
   um arquivo, um formato, um exercício marcado ou o lugar das questões no modelo. Depois de gerar,
   *Abrir arquivo* e *Abrir pasta*. Nenhuma saída sobrescreve um arquivo da sessão **nem o modelo**. Duas provas de
   mesmo nome em pastas diferentes geram JSONs `prova.json` e `prova_2.json` (na ordem dos documentos), cada um
   amarrado ao seu documento pelo número, e não pelo nome.

Ler o arquivo, inspecionar o modelo e gerar rodam num **fio de fundo**: os botões ficam desabilitados, o
cursor e o indicador de progresso aparecem, e a janela não congela. **Nenhum erro fecha ou trava a
janela**: uma falha do pipeline ou do núcleo vira um diálogo com a **mesma mensagem da CLI** (nunca um
traceback), e uma exceção inesperada num evento vira diálogo e vai, com o traceback, para
`%TEMP%\exercise_formatter_erro.log`.

**Onde ficam os dados do usuário.** A configuração (`config.json`, com `schema`: preferências, recentes,
marcações e campos por modelo) e a biblioteca (`modelos\`) ficam em `%APPDATA%\ExerciseFormatter\`; nada
disso entra no repositório. Ler ou gravar sem permissão, ou um `config.json` corrompido, não impede a
janela de abrir: ela volta ao padrão e avisa no painel de Avisos.

**Arquitetura.** `gui.py` só desenha e repassa eventos; o que decide está no `gui_controller.py`
(sem Tkinter nem fios: a tabela, o cartão dos quatro estados, a marcação, os campos, o *Gerar*
habilitado, a geração) e no `gui_config.py` (configuração e biblioteca). `gui_theme.py` é a aparência,
`gui_dialogs.py` os diálogos, `gui_tooltip.py` a ajuda ao passar o mouse e `gui_selftest.py` o autoteste. Os diálogos e as tarefas de fundo são
injetáveis, e é assim que os testes e o autoteste percorrem o fluxo sem diálogo modal.

`python -m exercise_formatter.gui --gui-selftest` monta a janela sem mostrá-la e percorre o fluxo
inteiro (carregar um TXT, escolher exercícios, gerar sem modelo, os quatro estados do modelo com a
marcação, os campos, a biblioteca, a troca de abas e a configuração lembrada numa nova sessão), tudo numa pasta
temporária e com os diálogos respondidos por código; o código de saída é 0 ou 1.

**Tema.** O Tcl às vezes falha ao ler o `sv.tcl` do tema Sun Valley (`TclError`, no Windows, em aberturas em
sequência). O carregamento tem **uma** nova tentativa, 150 ms depois; só se ela também falhar a janela fica no tema
simples (`clam`), e o painel de Avisos diz isso, discreto. Medido em 40 execuções do mesmo teste: 0 quedas para o
`clam` com a nova tentativa (1 em 30 com 50 ms de pausa; antes da nova tentativa, a queda era frequente).

**Tarefas em segundo plano.** Nunca duas ao mesmo tempo: com uma leitura ou uma geração em andamento, os
manipuladores que mexem no estado compartilhado (escolher e ler arquivo, recentes, remover, a tabela, os
formatos, o modelo, as opções de saída) ignoram o evento. Fechar a janela no meio cancela o `after` do executor
e da barra de progresso e descarta o resultado que chegar depois (nenhum `TclError`); os fios são `daemon`. O
resultado da leitura de um modelo que já não é o atual é ignorado. `ConfigStore.save` tem um `Lock` e um
temporário de nome único (4 fios gravando 50 vezes: 200 gravações, nenhuma perdida; antes, 64), e remover ou
recarregar um arquivo esquece as habilidades daquele número. O `--gui-selftest` ganhou os passos "duas leituras
seguidas" e "fechar com tarefa pendente".

**Troca de abas.** As quatro páginas são montadas **uma vez**, na abertura; o `Notebook` é só a barra das abas e
a troca mostra uma página e esconde as outras (`grid`/`grid_remove`), sem criar nem repovoar controle nenhum (o
autoteste cicla as abas e falha se a contagem de controles muda). O custo que sobra é o do tema sv-ttk, que
desenha os controles como imagens esticadas: o campo de texto custa por largura (um campo largo, 20 a 35 ms), por
isso os campos usam o estilo `Plain.TEntry`, com o campo do `clam` (um retângulo com borda, ~1 ms) nas cores do tema.
Medido na mesma máquina: de 208/282/380/247 ms (abas 1 a 4) para 150/212/147/155 ms.

`python -m exercise_formatter.gui --licenses` imprime os avisos de terceiros e o
texto integral da AGPL v3 (em UTF-8 com `errors="replace"`, seja qual for a code
page do console de quem chama: o © e os acentos saem inteiros e nada derruba a saída) e sai, sem abrir janela — é como o arquivo único, que
não leva arquivo ao lado, entrega os avisos.

`python -m exercise_formatter.gui --self-test ARQUIVO [--self-test-pdf]` (uso
interno) processa o arquivo sem abrir a janela, **exercita a exportação em Word**,
confere que o Tk inicializa e imprime `self-test OK: ...` (ou o traceback,
com código de saída 1). Serve para verificar uma instalação ou um
executável: rode-o contra um `.docx` para provar que o `python-docx` está
disponível.

A exportação é verificada por **ida e volta**: o documento lido é gravado
como `.docx` (uma vez em 1 coluna e outra em 2) e cada arquivo gerado é
**reextraído** pelo mesmo extrator; se a contagem de exercícios, equações
ou imagens não bater com a do original, o self-test falha. É a parte que
cobre o que só a escrita usa — reinjetar o OMML da equação e a imagem —,
código que ler um documento nunca toca. Por causa disso, o self-test exige
o `python-docx` mesmo quando a entrada é um TXT. Os arquivos gerados são
descartados; `--self-test-dir PASTA` os mantém (a pasta precisa existir), para
abrir no Word e medir o que **aquele** executável produziu.

O self-test exporta a **seleção padrão da interface**: os exercícios de **solução** de um PDF
ficam de fora (a interface os deixa desmarcados), e a ida e volta é conferida contra o que foi
exportado, e não contra o documento inteiro. De um DOCX ou TXT a conferência é exata. De um
**PDF**, o Word relido não tem a geometria da página: uma linha de número que o PDF sabia ser
de uma fração ("81.") volta a abrir exercício, e uma fórmula inline que saiu como imagem da
linha é uma imagem a mais. Então a regra para o PDF é que volte **ao menos** o que se exportou
(nenhum exercício nem imagem some) e as mesmas equações. Limitação: num PDF com frações desse
tipo, o que sobra na releitura pode esconder um exercício que sumiu (o teste do self-test usa
um PDF sem fração para provar que a perda é pega).

`--self-test-pdf`, opcional, acrescenta **depois** dessa verificação, que não
muda, a exportação em PDF em 1 e 2 colunas com o conversor **que aquele
executável tem**: `self-test-pdf OK: conversor …, 1 coluna(s): N bytes, 2
coluna(s): M bytes` (código 0); `self-test-pdf INDISPONIVEL: …` (código **2**)
quando não há conversor — é o que o onefile responde —; ou `FALHOU` (código 1).
Com `--self-test-dir`, os PDFs ficam na pasta, para abrir e olhar.

### Como biblioteca

```python
from exercise_formatter.pipeline.pipeline import run
from exercise_formatter.pipeline.json_export import to_json

document = run("caminho/para/prova.txt")
print(to_json(document))
```

Para DOCX (exige o extra `docx`):

```python
from exercise_formatter.pipeline.pipeline import run_docx
from exercise_formatter.pipeline.json_export import to_json

document = run_docx("caminho/para/prova.docx")
print(to_json(document))
```

Sem o `python-docx` instalado, `run_docx` levanta `ImportError` com a
instrução de instalação; o restante do pacote (TXT e CLI) segue
funcionando normalmente. Um arquivo que não é um DOCX válido levanta
`DocxReadError` (`extraction.docx`), com a exceção original da
biblioteca em `__cause__`.

Para PDF (exige o extra `pdfin`), `run_pdf`; o documento traz, além dos
exercícios e das imagens, o que foi retirado como elemento repetido de
página:

```python
from exercise_formatter.pipeline.pipeline import run_pdf

document = run_pdf("caminho/para/prova.pdf")
for element in document.discarded:      # DiscardedElement
    print(element.kind.value, element.example or element.image, element.pages)
```

O despachante `run_file` escolhe o pipeline pela extensão, como a CLI:

```python
from exercise_formatter.pipeline.pipeline import run_file

document = run_file("prova.docx")   # ou "prova.txt", "prova.pdf"; outra extensão
                                    # levanta UnsupportedFormatError
```

Para gerar um `.docx` novo a partir do que foi extraído (também exige o
extra `docx`):

```python
from exercise_formatter.output.docx_writer import ExamLayout, write_docx

write_docx(document, "prova_nova.docx")                      # uma coluna
write_docx(document, "prova_nova.docx", ExamLayout(columns=2))
```

O mesmo Word, como PDF (`write_pdf` para um documento, `write_exam_pdf` para a
prova montada, com os parâmetros de `write_docx` e `write_exam`):

```python
from exercise_formatter.output.pdf_writer import find_soffice, write_pdf

if find_soffice() is not None:                 # PATH ou instalação padrão
    write_pdf(document, "prova_nova.pdf", ExamLayout(columns=2))
```

E para montar uma prova com exercícios de mais de um documento:

```python
from exercise_formatter.output.docx_writer import ExamItem, write_exam

a, b = run_file("lista_a.docx"), run_file("lista_b.docx")
write_exam(
    [ExamItem(b, b.exercises[0]), ExamItem(a, a.exercises[2])],  # a ordem da prova
    "prova_montada.docx",
    preambles=[a],                                               # quem abre a prova
)
```

## Testes

```bash
pip install -e ".[docx,gui,pdfin]"
pip install pytest
pytest
```

Sem o extra `docx`, os testes que dependem do `python-docx` são
**pulados** (não falham) e o restante roda normalmente; o mesmo vale para
o extra `gui` e os testes de imagem na tela. Os testes do `--self-test`
entraram nessa lista quando ele passou a exercitar a exportação: mesmo os
que partem de um TXT precisam da biblioteca agora.

Os fixtures DOCX (`tests/fixtures/docx/`: formatação, hiperlinks, uma
prova pequena, uma prova de matemática com equações, uma prova com
imagens — que inclui a mesma figura referenciada por dois relacionamentos
diferentes, e um GIF ao lado de um PNG — e uma prova de estilos
misturados, a origem dos testes de geração: numeração fora de ordem,
três estilos de alternativa, negrito, itálico e tachado, equação, imagem
repetida e as duas espécies de quebra de linha — e uma prova de química,
com fórmulas escritas como texto comum: sobrescrito e subscrito misturados
no mesmo trecho, junto com negrito, e alternativas sem nenhum dos dois)
são binários e são gerados por código; um teste confere que os arquivos versionados
continuam iguais ao que o gerador produz. **As equações do fixture de
matemática foram escritas à mão, seguindo o formato OMML que o Word
grava** (frações, raízes, sobrescritos, fonte Cambria Math); não foram
exportadas do Word. Vale acrescentar, quando houver, um `.docx`
salvo de fato pelo Word como fixture adicional.

```bash
python tests/fixtures/generate_docx_fixture.py
```

- `tests/unit/` — testa cada componente isoladamente, com strings
  pequenas controladas.
- `tests/integration/` — roda o pipeline completo sobre os fixtures
  em `tests/fixtures/txt/`, cobrindo diferentes formatos de
  numeração/alternativa, documentos realistas e casos ambíguos. Inclui
  a CLI executada como processo real (`test_cli_subprocess.py`), que
  verifica o ponto de entrada, o código de saída e o encoding.

A prova montada com vários documentos é testada em
`tests/integration/test_output_combined.py`, com documentos de verdade do
pipeline e um gerado no próprio teste com a mesma chave de imagem e bytes
diferentes — para provar que cada exercício leva a sua figura.

Tachado e sobrescrito/subscrito têm cada um um arquivo que atravessa
todas as camadas — extração pelos dois caminhos do run (o comum e o do run
com imagem), domínio, JSON, gerador, ida e volta e remoção por item
(`tests/unit/test_strikethrough.py` e `tests/unit/test_vertical_align.py`),
porque cada um é uma mudança só, como a das imagens.

A exportação em PDF é testada **sem exigir o LibreOffice**: um `soffice` de
mentira (`fake_soffice`, em `tests/conftest.py`) — um lançador que chama um
script Python, como o `soffice.exe` real chama o `soffice.bin` — aceita os
mesmos argumentos e tem modos de falha e de travamento. Com ele se testa o
que importa: a resolução do conversor (a cópia embutida antes do PATH, e
empacotado **nunca** o PATH), o tempo limite que mata o lançador **e o
filho**, o processo que não fica pendurado (nem numa interrupção), a pasta
temporária e o perfil que não sobram, e a CLI e a GUI de ponta a ponta.
`tests/integration/test_pdf_real.py` usa o LibreOffice de verdade — equação,
imagem, química, 1 e 2 colunas, um caminho com espaços e acentos, e que nenhum
`soffice.bin` sobra — e **só roda onde ele existe** (`pip install
"exercise-formatter[pdfcheck]"` para ler o PDF); nos outros ambientes, é
pulado.

A leitura de PDF é testada com fixtures **gerados por código**
(`tests/fixtures/generate_pdf_fixture.py`; nenhum PDF real ou próprio entra
no repositório): texto com negrito/itálico por fonte e alternativas coladas,
duas colunas, página só de imagem, PDF protegido por senha, fonte de
matemática, imagem com máscara de transparência, cabeçalho/rodapé/número de
página/imagem decorativa repetidos e gabarito no fim. O **mesmo conteúdo por
produtores diferentes** — o PDF que o Word e o que o LibreOffice gravam de um
mesmo `.docx` gerado por código — é `*_libreoffice.pdf` (versionado, gerado
por `generate_pdf_fixture.py --libreoffice`) e `*_word.pdf` (não versionado:
os testes o geram na hora quando o Word está instalado, e são pulados quando
não está); `tests/integration/test_pdf_producers.py` compara as três leituras.
O invariante de texto para PDF (`tests/integration/test_pdf_integrity.py`)
roda sobre todos os fixtures, os do Word inclusive, e as limitações conhecidas
estão fixadas em `tests/unit/test_pdf_known_limitations.py` e, as que dependem
do produtor, em `test_pdf_producers.py`. Os testes de PDF são pulados sem o
PyMuPDF. `tests/integration/test_export_sweep.py` exporta para o Word, em 1 e
2 colunas, **todos** os fixtures legíveis (TXT, DOCX e PDF) e reabre cada
`.docx` gerado com o extrator do projeto; onde há o Word, ele abre sem reparo
os casos que já derrubaram a exportação (caractere de controle, mais de 26
alternativas), com um controle negativo que ele tem de recusar.

`tests/unit/test_packaging.py` cobre a ferramenta de `packaging/` (ver
"Empacotamento") sobre uma árvore falsa: o que sai, o que volta, que a licença
nunca é removida, e que o arquivo único **nunca** recebe o LibreOffice.

Os testes da interface gráfica são de quatro tipos: a lógica pura
(`test_gui_model.py`, `test_gui_formatting.py`, `test_gui_assembly.py`,
`test_gui_controller.py` e `test_gui_config.py`, sem janela), as regras de
importação por análise estática (`test_gui_architecture.py`), a janela
(`test_gui_window.py` e os de imagens, PDF de entrada e resumo de problemas),
que cria uma janela Tk real, mantida oculta, com os diálogos e as tarefas de
fundo de mentira, e o `--gui-selftest` (`test_gui_selftest.py`). Sem display
disponível, os que abrem o Tk são pulados.

### Fontes nos fixtures

Nenhum fixture versionado carrega fonte que não seja livre. Um PDF versionado
só **cita** uma das 14 fontes-base do PDF (Helvetica, Times, Symbol…, sem
programa de fonte dentro: os gerados por código) ou **embute** fontes livres
que vêm na cópia do LibreOffice do projeto — Caladea (Apache 2.0) e Carlito
(SIL OFL 1.1), as métricas da Cambria e da Calibri; Liberation Serif (SIL OFL
1.1); DejaVu Math TeX Gyre (licença do DejaVu, derivada da Bitstream Vera; hoje
não chega a nenhum PDF, ver abaixo). Os `.docx` versionados não embutem fonte
nenhuma: citam as do tema do `python-docx` (Cambria e Calibri), que o Word e o
LibreOffice resolvem na máquina de quem abre.

- **Word**: os PDFs que ele grava embutem as fontes da Microsoft (Cambria,
  Cambria Math). Não são versionados (`.gitignore`): a fixture `word_pdfs`
  (`tests/conftest.py`) os gera uma vez por sessão, numa pasta temporária,
  pela automação COM do Windows (cerca de 9 s), e os testes que os pedem são
  pulados sem o Word.
- **LibreOffice**: os PDFs saem de uma **cópia** do `.docx` só com fontes
  livres — Caladea e Carlito explícitas no lugar do tema, DejaVu Math TeX
  Gyre no lugar da Cambria Math — e com os arquivos dessas fontes
  **embutidos no `.docx`**. Embutir não depende de como a cópia do LibreOffice
  foi montada: uma cópia feita antes de `relocate_fonts` (ver
  "Empacotamento") tinha as fontes em `Fonts/`, onde o LibreOffice não as lê,
  e pedir Caladea dava Cambria, a da Microsoft de mesma métrica. As fórmulas o LibreOffice desenha na serifada
  padrão dele — Times New Roman no Windows —, qualquer que seja a fonte do
  `.docx`; a conversão do fixture usa um perfil com a tabela de substituição
  Times New Roman → Liberation Serif, a que ele usa onde não há Times. Por
  isso a fórmula do fixture continua em fonte **comum**, como na prática, e
  não na DejaVu Math TeX Gyre: a cobertura de fonte de matemática fica com o
  fixture gerado por código (`test_image_and_math.pdf`, fonte-base Symbol) e
  com os PDFs do Word.

`tests/integration/test_fixture_fonts.py` confere, com o PyMuPDF, as fontes de
cada PDF versionado e que nenhum `.docx` versionado embute fonte; onde há a
cópia do LibreOffice do projeto (`build/libreoffice`), regera os PDFs do
LibreOffice e confere que a leitura e as fontes batem com as versionadas.

## Empacotamento (Windows)

Gera um executável que roda numa máquina **sem Python instalado** — é o
que se leva para uma demonstração. O pacote em pasta (onedir) **não exige Python, Office, LibreOffice nem VC++
Redistributable**: o conversor de PDF e o runtime do Visual C++ (em `libreoffice\program\`) vão dentro. O PyInstaller é uma **ferramenta de
build**, não uma dependência do pacote: não entra no `pyproject.toml`.

```bash
pip install pyinstaller

# versão em pasta (onedir)
python -m PyInstaller --noconfirm --windowed --onedir --name Provarq \
    --paths src --distpath dist/onedir --workpath build/onedir \
    --exclude-module numpy --exclude-module fontTools --exclude-module charset_normalizer \
    src/exercise_formatter/gui.py

# versão em arquivo único (onefile)
python -m PyInstaller --noconfirm --windowed --onefile --name Provarq \
    --paths src --distpath dist/onefile --workpath build/onefile \
    --exclude-module numpy --exclude-module fontTools --exclude-module charset_normalizer \
    src/exercise_formatter/gui.py
```

Esses são os comandos do PyInstaller, e são exatamente o que
`python packaging/build.py onefile` roda. O **onedir com PDF** tem mais um
passo depois do PyInstaller — **copiar a pasta** `libreoffice\` (não é
`--add-data`: não são módulos Python) para ao lado do `.exe` — e é o que
`python packaging/build.py onedir` faz, junto com o arquivo de avisos e um teste
de fumaça (converter um documento com o `soffice` que ficou dentro do pacote).
A cópia do LibreOffice vem de `python packaging/build.py libreoffice`, que a
extrai do instalador oficial e a reduz **testando cada corte**; o passo a passo,
inclusive **como atualizar a versão**, está em [`packaging/README.md`](../packaging/README.md).

Onde fica cada build:

| Build | Caminho | Tamanho | Início |
| --- | --- | --- | --- |
| onefile | `dist/onefile/Provarq.exe` | 43,3 MiB (1 arquivo; 45.452.043 bytes) | ~2,2 a 2,3 s |
| onedir | `dist/onedir/Provarq/` (o `.exe`, `_internal/` e `libreoffice/`) | 525,2 MiB (2.634 arquivos; 550,7 MB) | ~0,7 a 0,9 s |

Tamanhos medidos em 2 de novembro de 2026, no último pacote real (soma dos bytes dos arquivos; o mesmo pacote do `docs/teste-fisico.md`), com a leitura de PDF (PyMuPDF), os recortes de
região, os sub/sobrescritos, a queda para imagem, as molduras e a tabela T1 de
ligaturas nas duas versões (nada disso trouxe dependência nova: só a biblioteca
padrão e o PyMuPDF, e o empacotamento não mudou).
Dos 525,2 MiB do onedir, 436,2 MiB (2.501 arquivos) são a cópia do
LibreOffice, que só é chamada sob demanda, na exportação em PDF; `_internal/` tem 82,4 MiB (130 arquivos)
e o `.exe` com dois arquivos de apoio, 6,6 MiB. O que cresceu desde a versão anterior (482,9 MiB) foi o PyMuPDF.
O onefile foi de 24,3 para 43,3 MiB pelo mesmo motivo, e continua sem o
LibreOffice e sem exportação em PDF (o botão fica desabilitado, e o
`--self-test-pdf` responde "indisponível"). Aberturas medidas em outubro de 2026: onedir 917,
697 e 709 ms; onefile 2.231, 2.334 e 8.859 ms, a última isolada (a máquina estava
mais ocupada que nas rodadas anteriores, quando as aberturas foram de 0,35 a 0,43
s e de 1,3 a 1,7 s: o mesmo executável varia muito com a carga e o antivírus).

(Início medido do lançamento do `.exe` até a janela aparecer — o primeiro
processo `Provarq` com janela —, em três aberturas por rodada.
Varia com a carga da máquina e com o antivírus, que examina de novo o que o
onefile descompacta a cada execução: nas rodadas anteriores, o mesmo
executável chegou a ser ~3 vezes mais lento com a máquina ocupada. O onefile
leva de três a quatro vezes o onedir.)

**Por que o PDF só existe no onedir.** Embutir o LibreOffice num arquivo único
é possível — o `.exe` fica com 275 MiB —, mas o arquivo único se **descompacta em
`%TEMP%` a cada execução**, e com a cópia dentro a janela leva **6,3 a 13,1 s**
para abrir, contra 0,75 a 1,1 s sem ela (5 aberturas: 10,9; 10,6; 6,3; 6,5 e
13,1 s). Está decidido e medido, e `build.py onefile` não copia nada; testes
garantem isso.

**Qual usar.** O **onefile** é um arquivo só: cabe num pendrive e não
tem como alguém copiar "só o .exe" e quebrar. Em troca, ele se
descompacta em `%TEMP%` a cada execução — daí o dobro do tempo para
abrir — e um executável único empacotado é o formato que mais costuma
disparar falso positivo de antivírus e aviso do SmartScreen. O
**onedir** abre mais rápido e tende a ser mais discreto para o
antivírus, mas é uma pasta inteira: precisa ser copiada junto, o `.exe`
sozinho não funciona. Para demonstração ao vivo, o onedir; para carregar
no bolso, o onefile.

`--windowed` (= `--noconsole`) evita a janela preta de terminal. **Nenhum
`--hidden-import` ou `--collect-all` foi necessário**: `python-docx`,
`lxml`, o Tcl/Tk e o Pillow são detectados sozinhos, e os plugins de
formato do Pillow (JPEG, BMP, GIF…) vieram junto — o que se conferiu não
foi a presença dos arquivos, e sim que o `--self-test` do executável
**decodifica** as imagens (ver abaixo), que é o que realmente importa.

Isso vale também para o caminho de **escrita**, que foi verificado à
parte por não compartilhar código com o de leitura: `docx.image.png`,
`.jpeg`, `.gif`, `.bmp`, `.tiff` e `docx.parts.image` — usados só ao
inserir uma figura — entram sozinhos na análise, porque o `python-docx`
os importa estaticamente. A prova de que funcionam é a ida e volta da
exportação no `--self-test`, não a lista de módulos.

Nada disso é versionado: `build/`, `dist/` e `*.spec` estão no
`.gitignore`.

Os executáveis descritos aqui foram gerados a partir do código atual: o
**onedir** traz a exportação em PDF (a pasta `libreoffice\` e o arquivo de
avisos de terceiros) e o **onefile** só ganhou o botão, desabilitado. Ambos
contêm o sobrescrito/subscrito — lido do `w:vertAlign` e inferido de texto
deslocado —, as colunas **Sobrescrito** e **Subscrito** e a largura mínima
medida da janela, além da prova montada com vários arquivos (grupos por
arquivo, "Incluir", ordem de exportação), das duas correções do gerador
(imagem que estourava a coluna e destaque do marcador e do rótulo), do
tachado e dos controles de formatação por item — conferidos **dentro do
pacote**, e não só no ambiente de desenvolvimento (ver a validação abaixo).
Para um documento sem sobrescrito/subscrito, o `.docx` gerado é idêntico,
parte por parte, ao do executável anterior (conferido com a lista da FUVEST
e o `test_mixed_styles.docx`, antes da inferência existir).

**Verificando um build** sem precisar clicar em nada, com o
`--self-test` do próprio executável (ver a seção da interface gráfica):

```bash
dist/onedir/Provarq/Provarq.exe --self-test tests/fixtures/docx/test_images.docx
# self-test OK: docx, 3 exercicio(s), 1 equacao(oes), 5 imagem(ns) em 2 arquivo(s),
# 2 decodificada(s), Tcl/Tk 9.0.4,
# ida e volta (exercicio/equacao/imagem) 1 coluna(s): 3/1/5, 2 coluna(s): 3/1/5, 0 erros
```

(uma linha só na saída real; quebrada aqui para caber.)

O resultado tem de ser igual ao do ambiente de desenvolvimento. Rodar
contra um `.docx` é o que prova que o `python-docx` foi empacotado; com
`test_images.docx` e `test_math.docx` prova-se também imagem e equação.
O `N decodificada(s)` é o que prova o **Pillow**: se ele ou o plugin de um
formato não tivessem sido empacotados, o número cairia para zero sem
nenhum erro aparente. A **ida e volta** no fim é o que prova a exportação:
um executável a que faltasse a parte de escrita passaria em todo o resto e
só quebraria na mão do usuário, ao clicar em **Exportar Word…**.

**Validação com a prova real** (lista da FUVEST, 10 questões, 14 imagens),
rodando **do pacote**, nas duas versões:

```bash
dist/onefile/Provarq.exe --self-test lista.docx --self-test-dir saida/
# self-test OK: docx, 10 exercicio(s), 0 equacao(oes), 14 imagem(ns) em 11 arquivo(s),
# 11 decodificada(s), Tcl/Tk 9.0.4,
# ida e volta (exercicio/equacao/imagem) 1 coluna(s): 10/0/14, 2 coluna(s): 10/0/14, 0 erros
```

Os `.docx` guardados por `--self-test-dir`, abertos no Word, saem iguais
aos do ambiente de desenvolvimento nas duas versões do executável:

| Colunas | Tamanho | Páginas | Palavras | Imagens | Maior imagem | Área útil da coluna | Marcadores em negrito |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 311 KB | 9 | 2172 | 14 | 4,09 pol | 6,00 pol | 60 de 60 |
| 2 | 311 KB | 7 | 2172 | 14 | 2,75 pol | 2,75 pol | 60 de 60 |

As duas últimas colunas são as duas correções do gerador vistas **dentro
do `.exe`**: em 2 colunas, a tabela do exercício 1 e o somatório do
exercício 6 (colados como imagem, de 4,1 e 4,0 pol na origem) saem com a
largura exata da coluna, e o número dos 10 exercícios e os 50 rótulos de
alternativa saem em negrito. No PDF exportado pelo Word, as duas figuras
terminam na borda da coluna, sem invadir o texto vizinho. O tachado também
é escrito pelo pacote: no `test_mixed_styles.docx`, o "9" da alternativa
tachada volta tachado nos dois layouts.

O **resumo dos problemas repetidos** na coluna Problemas da árvore (ver a
seção da interface gráfica) não é exercitado pelo `--self-test`, que não
desenha a árvore; foi conferido na janela do ambiente de desenvolvimento, com
a lista da FUVEST (o exercício 8 mostra "20 marcas de sobrescrito/subscrito
inferidas" na célula e as 20 mensagens no painel de detalhe). O pacote roda o
mesmo `gui_model`, e o duplo-clique dos dois `.exe` abre a janela normalmente.

O **sobrescrito/subscrito inferido** também roda dentro do pacote: a lista
da FUVEST gerada pelos dois executáveis tem o mesmo `document.xml` que a
gerada no ambiente de desenvolvimento, com os 39 `w:vertAlign` (16
sobrescritos, 23 subscritos) das marcas deduzidas — e a lista de origem não
tem nenhum. Aberta no Word, a reação da questão 8 sai
`I. CaO(s) + H₂O(ℓ) ⇌ Ca²⁺(aq) + 2OH⁻ (aq)`, com o índice e as cargas na
posição certa, nos dois layouts; os créditos de fonte saem na linha. O
`--self-test` do pacote dá o mesmo resultado do ambiente de
desenvolvimento também para `test_chemistry.docx` e
`test_shifted_marks.docx`.

Para a saída aparecer, o executável precisa ser chamado **de um
terminal**: sem console, a GUI usa `AttachConsole` para se anexar ao
console de quem a lançou (num duplo-clique não há nenhum, a chamada
falha em silêncio e a janela abre normalmente).

Este projeto foi empacotado com **Python 3.14 e Tcl/Tk 9.0**, sem
precisar de um Python mais antigo só para o build.

Nas duas versões, o duplo-clique foi revalidado depois desta geração: a
janela abre (ver os tempos na tabela acima), responde, mostra a barra com
**Exportar Word…** e **Remover arquivo** desabilitados até haver o que
exportar ou remover, as colunas **Incluir**, **Negrito**, **Itálico**,
**Tachado**, **Sobrescrito** e **Subscrito** na árvore e o painel de
**ordem de exportação** ao lado, e
fecha sem deixar processo para trás nem caixa de erro do Windows.

O que o `--self-test` **não** exercita é a montagem com vários arquivos:
ele recebe um arquivo só. A prova montada usa os mesmos módulos que o
self-test já prova dentro do pacote (o `write_exam` é o caminho de toda
exportação agora) mais lógica em Python puro; foi validada no ambiente de
desenvolvimento, abrindo no Word uma prova montada com a lista da FUVEST e
o `test_math.docx`, com um exercício excluído e a ordem mexida.

**Validação da exportação em PDF, dentro dos pacotes** (lista real da FUVEST,
10 questões, 14 imagens):

```bash
mkdir saida
dist/onedir/Provarq/Provarq.exe --self-test lista.docx --self-test-pdf --self-test-dir saida/
# self-test OK: docx, 10 exercicio(s), 0 equacao(oes), 14 imagem(ns) em 11 arquivo(s), ...
# self-test-pdf OK: conversor ...\libreoffice\program\soffice.exe, 1 coluna(s): 211465 bytes, 2 coluna(s): 215526 bytes
```

- **onedir**: os PDFs saem com **9 páginas em 1 coluna e 7 em 2** (as mesmas do
  Word), em ~11 s no total (o self-test mais as duas conversões), e os
  tamanhos são idênticos aos da investigação que precedeu esta versão. Abertos:
  as duas colunas, a tabela e as fotos **dentro** da coluna, e as marcas de
  sobrescrito e subscrito no lugar (`H₂O`, `Ca²⁺`, `OH⁻`, `CO₃²⁻`). A prova de
  matemática sai com as equações renderizadas (fração, raiz, expoente).
  Nenhum `soffice` sobra depois.
- **onefile**: o mesmo `--self-test-pdf` responde `INDISPONIVEL` (código 2), e o
  `--self-test` de sempre dá saída idêntica à do ambiente de desenvolvimento nos
  cinco fixtures, como o onedir.
- **Tempo por PDF**: ~3,7 s dentro do pacote nesta máquina (mais lenta hoje; ~2 s
  com ela livre), porque cada chamada cria um perfil novo do LibreOffice.

- **PDF de entrada nos pacotes** (outubro de 2026): o `--self-test` dos dois executáveis e o do
  ambiente de desenvolvimento, com os 8 fixtures DOCX, 6 fixtures PDF (sub/sobrescritos,
  queda para imagem, molduras, ligaturas T1, soluções, falsos marcadores) e o roteiro de
  validação (seleção padrão: as 24 soluções fora), dão a **mesma linha** e o **mesmo
  `word/document.xml`** em 1 e em 2 colunas; o PDF do onedir para o roteiro sai com 10
  páginas em 1 coluna e 7 em 2, sem U+FFFD. O `C5 - TEORIA` sai dos dois pacotes sem
  U+FFFD, com "confira" e as aspas.

**Avisos de terceiros.** Uma fonte só, `src/exercise_formatter/pipeline/third_party.py`.
O **PyMuPDF/MuPDF** vai nas duas versões, sob a **AGPL v3**: o onedir traz
`THIRD_PARTY_NOTICES.txt` (com o aviso e os endereços do código-fonte do
PyMuPDF, do MuPDF e deste programa, <https://github.com/thiagosilva7xx/exercise-formatter>) e `LICENSE-AGPL-3.0.txt` na raiz; o **onefile** não leva arquivo
ao lado e os entrega com `Provarq.exe --licenses`, que imprime os
avisos e o texto da licença. O onedir traz também, dentro
de `libreoffice\`, `LICENSE.html`, `license.txt` e `NOTICE` **intactos**, como
vieram. A cópia é o LibreOffice 26.8.0.3 (The Document Foundation), sob a
**Mozilla Public License 2.0**, com componentes de terceiros e fontes sob a
**SIL Open Font License 1.1**, cujos textos estão nesses arquivos. Nada do
LibreOffice é modificado — só arquivos são removidos — e o código-fonte exato
desta versão é publicado em
<https://download.documentfoundation.org/libreoffice/src/26.8.0/>
(`libreoffice-26.8.0.3.tar.xz`, commit `bce0998afefdbc355585ca324285661a2170ba77`).
"LibreOffice" é marca da The Document Foundation; este projeto não é afiliado a
ela, e o nome não faz parte do nome do produto. Atualizar a versão exige
atualizar esse aviso (um teste confere que ele bate com o lock).

O que continua **fora** desta verificação, e só pode ser feito à mão: rodar
o executável de um pendrive, numa máquina Windows que não seja a de
desenvolvimento, de olho no SmartScreen e no antivírus — e, para o onedir, com
o PDF: as fontes da máquina (o LibreOffice usa a Cambria e a Calibri **do
Windows** quando existem; as da cópia — Caladea e Carlito, de mesma métrica,
Liberation, DejaVu, Rubik e as outras — ficam em
`libreoffice/share/fonts/truetype`, onde ele as registra ao iniciar, e
`tests/integration/test_libreoffice_copy_fonts.py` confere que uma fonte que
só existe na cópia sai no PDF; numa máquina **sem** a Cambria, a troca pela
Caladea não foi testada), e o antivírus examinando
os 2.609 arquivos (167 dos 168 binários do LibreOffice são assinados pela The
Document Foundation; o nosso `.exe` continua sem assinatura, como sempre).

## Identificação de exercícios e alternativas

Baseada em regex configuráveis (`exercise_formatter/patterns.py`), aplicados ao
início de cada linha — não em heurística semântica ou IA. Formatos
reconhecidos nesta versão:

- Exercícios: `1.`, `1)`, `01 -`, `Questão 1`, `Exercício 1` (com ou sem
  acento, com ponto, dois-pontos ou hífen opcional depois do número)
- Alternativas: `a)`, `A)`, `(A)` — rótulos de `A` a `E`

O marcador pode terminar em espaço (`1. Qual é...`) ou no fim da linha
(`1.` sozinho, com o enunciado começando na linha seguinte).

**Alternativas na mesma linha do enunciado.** Num PDF (e num DOCX digitado) é comum
`Qual delas é verdadeira? a) I  b) II  c) III  d) IV`, ou só o `a)` depois do enunciado e o
`b)`, `c)`, `d)` nas linhas seguintes. O parser só vê rótulos no início de uma linha, então o
texto é dividido **antes** (`parsing/inline_alternatives.py`): o espaço que vinha antes do
rótulo vira uma quebra de linha (um caractere por outro — nada é apagado e as posições não
mudam) e cada exercício assim dividido recebe um aviso em `issues` ("alternativas na mesma
linha do enunciado…"), sem rebaixar a confiança. A regra é conservadora, porque `a)` no meio da
prosa é comum ("resolva o item a) do problema"): o primeiro rótulo é `a`/`A` e vem depois de
um fim de frase (`?`, `:`, `.`, `!`) ou do fim de um trecho em negrito; tem de haver a
**sequência** (`b)` na mesma linha, ou no começo do parágrafo seguinte, na mesma caixa e na
mesma forma, com texto entre os rótulos e não uma conjunção solta); um parágrafo que já começa
por `a)` só é dividido com pelo menos três rótulos na linha. Um `a)` isolado fica no enunciado.
Se o parágrafo tem **mais de uma** sequência assim (`Considere os pontos: (a) x > 0 e (b) y > 0. Qual a relação?
a) I  b) II  c) III`), as alternativas são a **última** (ficam no fim do enunciado), as anteriores continuam
como texto do enunciado, e o exercício recebe o aviso "enumeração dentro do enunciado mantida como texto; confira
as alternativas" e confiança média.

## Texto fora dos exercícios

Cabeçalhos de prova, dados da instituição e instruções gerais ficam em
`ExerciseDocument.preamble` (`Preamble`, com `blocks` e `position`).
Um documento sem nenhum marcador reconhecido resulta em zero
exercícios e todo o conteúdo no preâmbulo — nada é descartado.

## Conteúdo como blocos

O conteúdo de `Statement`, `Alternative` e `Preamble` não é uma `str`,
e sim uma lista de blocos (`blocks: list[Block]`), de dois tipos:

- `TextBlock(text, is_bold=False, is_italic=False, is_strikethrough=False,
  vertical_align=VerticalAlign.BASELINE)` — texto, com a formatação que o
  formato de origem carregar (`is_strikethrough` é o tachado simples do
  Word, `w:strike`; `vertical_align` é o sobrescrito/subscrito, `w:vertAlign`,
  de fórmulas escritas como texto: "H₂O", "Ca²⁺"). `vertical_align` é **um
  campo só**, um `VerticalAlign` com os valores do próprio Word
  (`baseline`, `superscript`, `subscript`), e não dois booleanos: um
  trecho é sobrescrito **ou** subscrito, e dois booleanos soltos permitiriam
  representar os dois ao mesmo tempo, um estado que não existe. O texto não
  é convertido: o "2" de "H₂O" continua sendo o caractere "2", e a posição
  vai no campo;
- `EquationBlock(xml, is_display=False)` — uma equação (Office MathML),
  guardada como XML e **não como texto**: `xml` é o nó `m:oMath` (em
  linha) ou `m:oMathPara` (em destaque, `is_display=True`) como veio do
  documento. O sistema não interpreta nem converte a matemática; o bloco
  existe para que um gerador de saída saiba que ali há uma equação a
  reinjetar.
- `ImageBlock(image, content_type, width_emu, height_emu)` — uma imagem,
  na posição em que estava. Os **bytes não ficam no bloco**: `image` é a
  chave da imagem física em `ExerciseDocument.images`. `width_emu` e
  `height_emu` são o tamanho de **exibição** desta ocorrência
  (`wp:extent`), que não é o tamanho nativo do arquivo — a mesma figura
  pode aparecer em tamanhos diferentes. O exercício que contém imagem
  continua sendo sinalizado em `issues`.

Um TXT não carrega formatação, equações nem imagens: o parser TXT gera
sempre **exatamente um `TextBlock`** por campo, com `is_bold`,
`is_italic` e `is_strikethrough` falsos, `vertical_align` na linha
(`baseline`), e nunca um `EquationBlock` ou
`ImageBlock`.

`Block` é uma classe comum, não abstrata: os dois tipos não
compartilham comportamento, então não há contrato a formalizar. Quem
consome trata cada tipo explicitamente, e o exportador levanta
`TypeError` diante de um tipo que não conhece.

No JSON, cada bloco tem um discriminador `type`:

```json
"statement": {
  "blocks": [
    {"type": "text", "text": "Qual é a capital do Brasil?",
     "is_bold": false, "is_italic": false, "is_strikethrough": false,
     "vertical_align": "baseline"}
  ],
  "position": {"start_offset": 3, "end_offset": 31, "start_line": 1, "end_line": 2}
}
```

Uma equação sai com `type: "equation"`, distinta do texto:

```json
{"type": "equation",
 "xml": "<m:oMath xmlns:m=\"http://schemas.openxmlformats.org/officeDocument/2006/math\">...</m:oMath>",
 "is_display": false}
```

E uma imagem com `type: "image"`, que **aponta** para a imagem física em
vez de carregar os bytes:

```json
{"type": "image", "image": "word/media/image4.png",
 "content_type": "image/png", "width_emu": 190500, "height_emu": 469900}
```

As imagens físicas ficam numa coleção no nível do documento, uma entrada
por arquivo, com os bytes em base64:

```json
"images": {
  "word/media/image4.png": {
    "content_type": "image/png", "size_bytes": 412, "data_base64": "iVBORw0KGgo..."
  }
}
```

Um TXT nunca tem imagens: `"images": {}`. O JSON tem as mesmas chaves nos
três formatos — inclusive `discarded_page_elements`, os elementos repetidos
de página retirados do texto, que só um PDF preenche (TXT e DOCX: `[]`):

```json
"discarded_page_elements": [
  {"kind": "header_footer", "count": 52, "normalized": "# / #",
   "example": "1 / 52", "pages": [1, 2, 3, "..."]},
  {"kind": "decorative_image", "count": 52, "image": "page1_image0.png",
   "pages": [1, 2, 3, "..."]}
]
```

`kind` é `header_footer`, `page_number` ou `decorative_image`; `count` é o
número de ocorrências (`len(pages)`); uma entrada por forma normalizada (cada
número vira `#`), com o texto exato da primeira ocorrência em `example`.

Cada exercício traz `"kind"`: `statement` (enunciado, o padrão: TXT e DOCX são
sempre assim), `solution` ou `undefined` (ver "Enunciados e soluções", mais
abaixo). O JSON traz **todos** os exercícios, sempre.

Um PDF também preenche `regions`, as regiões recortadas da página — fórmulas
e figuras vetoriais (ver "Recortes de região"); TXT e DOCX: `{}`. Cada uma
traz o texto extraído dela (nada se perde) e aponta para a imagem do recorte,
que fica em `images` como qualquer outra:

```json
"regions": {
  "region1": {"kind": "formula", "mode": "display", "page": 12,
              "bbox": [174.2, 66.4, 486.3, 97.1],
              "text": "Se f(n) =\nn + 1\nn", "alt_text": "Se f(n) = n + 1 n",
              "image": "page12_crop0.png", "latex": null, "possible_table": false,
              "exercise_kind": "statement"}
}
```

`kind` é `formula` ou `figure`; `mode`, `display` (o recorte substitui o
texto na exibição) ou `inline` (o texto fica; só fórmula); `bbox` é o
retângulo recortado, em pontos, na página (origem no canto superior
esquerdo); `text` são as linhas da região na ordem de leitura; `alt_text`, o
mesmo texto numa linha só (o texto alternativo da imagem no Word); `latex` é
sempre `null` nesta versão (ver "Ponto de extensão"); `possible_table`
marca uma figura de retas em grade com texto dentro; `exercise_kind` é o `kind`
do exercício a que a região pertence, pela posição (`null` no preâmbulo). Um bloco aponta para a
região dele em `"region"`: um bloco de imagem que é o recorte (fórmula em
destaque, figura), ou um bloco de texto que pertence a uma fórmula inline. A
chave só aparece nos blocos que a têm. Não há versão do esquema no JSON: as
chaves novas são acréscimos, e um leitor antigo que as ignore continua lendo
o resto.

O campo `text` que existia diretamente em `statement`, `alternatives[]`
e `preamble` foi substituído por `blocks`. Um bloco sem serialização
definida levanta `TypeError` em vez de ser omitido. `raw_text` e as
posições (`SourcePosition`) não mudaram.

## Confiança e rastreabilidade

Cada `Exercise` carrega:

- `confidence` (`high` / `medium` / `low`) e `issues` (lista de
  mensagens legíveis) — o parser sinaliza ambiguidades em vez de
  "adivinhar" a estrutura correta. A confiança só é rebaixada, nunca
  elevada. Sinais emitidos hoje:

  | Situação | Confiança |
  | --- | --- |
  | Enunciado vazio | `low` |
  | Menos de duas alternativas | `low` |
  | Rótulos de alternativa duplicados | `low` |
  | Identificador de exercício duplicado no documento | `low` |
  | Numeração que regride ou repete (1 depois de 1) | `low` |
  | Rótulos fora da sequência A-B-C | `medium` |
  | Numeração que avança pulando (5 depois de 2) | `medium` |
  | Contém imagem (DOCX ou PDF): a figura não é lida como texto | `medium` |
  | Trecho de fórmula num PDF (fonte de matemática ou alfabeto matemático), uma mensagem por trecho | `medium` |
  | Sobrescrito/subscrito inferido de texto deslocado (DOCX), uma mensagem por trecho | não muda |

  A marca inferida entra em `issues` mas **não** rebaixa a confiança: a
  confiança fala da estrutura do exercício, e ali a estrutura e o texto
  estão completos — só a posição vertical de um trecho foi deduzida, e o
  pior erro possível é cosmético. É a diferença para a imagem, cujo
  conteúdo não é lido.

  A distinção entre os dois casos de numeração é deliberada: pular
  questões acontece em provas reais (questões anuladas, recortes de
  caderno), enquanto uma numeração que regride é o sinal objetivo
  típico de um marcador falso-positivo — uma lista numerada dentro do
  enunciado, por exemplo.
- `position` (offset de caractere e número de linha, início e fim) em
  `Exercise`, `Statement`, `Alternative` e `Preamble` — para auditoria
  e revisão manual futura.
- `raw_text` — o bloco original, sem nenhuma modificação.

Duas invariantes valem para qualquer documento e são verificadas sobre
todos os fixtures em `tests/integration/test_document_integrity.py`:

- **nada se perde** — o preâmbulo e os blocos dos exercícios, juntos,
  cobrem o arquivo inteiro, caractere a caractere;
- **nada é reescrito** — todo texto de `statement` e `alternatives`
  existe literalmente no documento de origem.

Para PDF, que retira de propósito os elementos repetidos de página, o
invariante tem duas partes, verificadas em `tests/integration/test_pdf_integrity.py`:
o que some entre o PDF (lido direto pelo PyMuPDF) e o texto do documento é
**exatamente** o que ficou registrado em `discarded`, e o texto que fica é
coberto inteiro por preâmbulo e exercícios.

## Suporte a DOCX

O DOCX passa pelo **mesmo segmentador e parser do TXT**: os mesmos
padrões de `patterns.py` decidem onde começa cada exercício e cada
alternativa, e `confidence` e `issues` são calculados pelas mesmas
regras. Não há uma segunda implementação dessa lógica. Um DOCX com o
texto de um TXT (um parágrafo por linha) produz exatamente o mesmo
resultado — isso é verificado em todos os fixtures TXT
(`tests/unit/test_docx_parser.py` e `tests/integration/test_pipeline_docx.py`).

O que o DOCX acrescenta é a formatação: cada enunciado, alternativa e
preâmbulo é dividido em `TextBlock`s, um por trecho com a mesma
formatação (`is_bold`, `is_italic`, `is_strikethrough`, `vertical_align`). O rótulo da
alternativa (`a)`) e o
marcador do exercício (`1.`) não entram nos blocos, e a formatação deles
não vaza para o texto. Os separadores entre parágrafos de um mesmo
enunciado viram blocos `"\n"` sem formatação; blocos nunca são vazios.

**Posições.** `raw_text` e `SourcePosition` referem-se ao texto do
documento: os parágrafos unidos por `"\n"` (função
`parsing.docx_parser.document_text`). A linha `N` é o parágrafo `N`,
contando os vazios. A invariante do projeto vale nesse texto: preâmbulo
mais o `raw_text` dos exercícios reconstituem o documento. Nesse texto,
**cada equação ocupa um único caractere, U+FFFC** (OBJECT REPLACEMENT
CHARACTER, o marcador Unicode de "objeto inline"): assim `raw_text` e as
posições continuam coerentes, e uma alternativa que é só uma equação
não parece vazia. O XML da equação está no `EquationBlock`, não no
`raw_text`.

**Hiperlinks.** O texto visível de um hiperlink é extraído, na ordem do
documento e com a formatação dos seus runs, como qualquer outro trecho
(`paragraph.runs` do `python-docx` não o inclui; o extrator usa
`iter_inner_content()`). O destino (URL) do link não faz parte do modelo:
só o texto que o leitor vê é preservado.

**Equações (Office MathML).** Uma equação (`m:oMath` em linha ou
`m:oMathPara` em destaque) é extraída como `MathRun` — irmão do `RawRun`,
sem atributo `text` de propósito, para que código que junte o texto de um
parágrafo falhe em vez de descartá-la em silêncio — e chega ao JSON como
um bloco `equation`, **na posição em que estava**, entre o texto, os
links e outras equações do mesmo parágrafo. O XML é o do nó, sem as
declarações de namespace que a equação não usa (o fragmento continua
completo: pode ser lido e reinjetado sozinho). Identificação de
exercícios, `confidence` e `issues` não conhecem equações: para o parser,
o documento é o texto com um marcador U+FFFC no lugar de cada uma.

**Imagens.** Uma imagem (`w:drawing`) é extraída como `ImageRun` — irmã do
`RawRun`, também sem `text` de propósito — e chega ao JSON como um bloco
`image`, na posição em que estava, com os **bytes preservados**.

- O `r:embed` do `w:drawing` é resolvido até a parte do pacote pela própria
  resolução do `python-docx` (`part.related_parts`), sem reler o `.rels` à
  mão. O `content_type` vem daí, ou seja, do `[Content_Types].xml` — não é
  adivinhado pela extensão do nome do arquivo.
- **Os bytes de cada arquivo são guardados uma vez só**, em
  `ExerciseDocument.images`, chaveados pelo nome da parte
  (`word/media/image4.png`); cada `ImageBlock` referencia a chave. Numa
  prova real a mesma figura aparecia em três alternativas do mesmo
  exercício, por três `r:embed` diferentes: é um arquivo só no `.docx`, e
  é uma entrada só aqui. Além de mais barato, "a mesma figura aparece três
  vezes" é informação real do documento.
- O tamanho de **exibição** (`wp:extent`, em EMU, sem conversão) fica no
  bloco, porque é próprio de cada ocorrência.
- O exercício que contém imagem continua sendo sinalizado em `issues`, com
  confiança `medium`: o conteúdo da imagem está preservado, mas não é
  texto, e quem revisa precisa olhar a figura.

Isso fecha uma lacuna encontrada numa lista real: as frações das
alternativas tinham sido **coladas como imagem**, então sumiam sem deixar
rastro (uma alternativa saía como "do volume da mina de grafite inicial e
.") e o exercício continuava com confiança **alta** — nada indicava que
faltava conteúdo. Note que uma imagem vive dentro de um `w:r`, e o
`run.text` do python-docx não a enxerga; o extrator percorre o interior do
run para achá-la.

**Zip bomb.** Antes de abrir um DOCX ou um modelo, o ZIP é conferido (`extraction/zip_limits.py`, só o índice, sem
descompactar): até 10 000 entradas, 512 MB por entrada, 1 GB no total, e razão de compactação até 100 em partes
de mais de 1 MiB; fora disso, `DocxReadError` (ou `ModelError`) em português. As entidades XML externas e em
expansão não são resolvidas, e uma imagem enorme (a "bomba de descompressão" do Pillow) não é decodificada para a
pré-visualização.

**Nada some em silêncio.** O corpo é percorrido na ordem do documento:

- **Tabelas** (linhas e células em ordem de leitura, também as aninhadas) e controles de conteúdo de bloco
  (`w:sdt`): cada parágrafo de célula vira um parágrafo extraído. Um exercício com texto vindo de tabela recebe o
  aviso "texto de tabela linearizado: confira a ordem" e **confiança média**.
- **Dentro do parágrafo**, entram o texto de `w:ins`, `w:moveTo`, `w:sdt`, `w:smartTag`, `w:fldSimple` e hiperlinks.
  O texto excluído por alteração rastreada (`w:del`, `w:moveFrom`) **não** entra, e o exercício diz "texto excluído
  por alteração rastreada ignorado".
- **Caixas de texto** (`w:txbxContent`): o texto entra como parágrafos logo depois do parágrafo âncora, com o aviso
  "texto de caixa de texto". Em `mc:AlternateContent` só o `mc:Choice` é lido (o `mc:Fallback` repete o conteúdo).
- **Cabeçalhos, rodapés, notas de rodapé e de fim** do arquivo de entrada **não são lidos**, mas ficam registrados
  (um aviso, e o JSON em `discarded_page_elements`, tipo `docx_part`).

### Sobrescrito e subscrito sem `w:vertAlign` (inferidos)

O Word grava "H₂O" digitado com Ctrl+= como `w:vertAlign`, e é isso que
vira `vertical_align`. A lista real da FUVEST não tem **nenhum**
`w:vertAlign`: o "2" de "H2O" e o "2+" de "Ca2+" estão gravados como texto
**deslocado** (`w:position`, em meios-pontos) e **diminuído** (`w:sz`). Para
esses documentos, o extrator **infere** a posição vertical e a grava no
mesmo `vertical_align` — domínio, gerador, JSON e tela não mudam, e os
controles de Sobrescrito/Subscrito valem para ela como para qualquer outra.

Deslocamento sozinho não basta: o mesmo documento desloca e diminui
créditos de fonte inteiros ("Boletim Escolar Imaginário, 2001-02"). A regra
exige um trecho **curto** (até 3 caracteres visíveis) e **deslocado**, e
mais uma de duas coisas:

- fonte **visivelmente menor** (até 80%) que o texto em volta — o "2" de
  H2O: 8 pt no meio de 14 pt, deslocado −1; ou
- deslocamento **grande** (6 meios-pontos ou mais), mesmo sem fonte menor —
  o "−" de OH⁻, 14 pt, deslocado +9.

Positivo sobe (sobrescrito), negativo desce (subscrito). Um `w:vertAlign`
explícito sempre prevalece.

Como os números foram escolhidos, medidos nas quatro listas reais
disponíveis:

- **nenhum crédito de fonte passa de 2 meios-pontos** de deslocamento, e o
  "−" das cargas é sempre +9 — o limite de 6 fica entre os dois, com folga;
- **"texto em volta" é o trecho não deslocado mais próximo** no parágrafo,
  e não o vizinho imediato. Dois pedaços curtos de crédito — `"In: "` e um
  `"."`, 8 pt e deslocados −1 — ficam ao lado do título do livro em 12 pt,
  também deslocado: comparados a ele, seriam "menores" e virariam
  subscrito. Num crédito de fonte todos os trechos estão deslocados, e sem
  texto não deslocado não há "em volta".

Resultado na lista FUVEST: **39 marcas inferidas, nenhuma em crédito de
fonte** — as cargas (`Ca²⁺`, `Cd²⁺`, `CO₃²⁻`, `OH⁻`), os índices das fórmulas
(`H₂O`, `CO₂`, `CaCO₃`, `Ca(NO₃)₂`), os expoentes de unidade e de potência
(`mg·L⁻¹`, `g·mol⁻¹`, `10⁻¹⁶`) e os índices de variáveis em texto (`𝑀₁`,
`𝑎₁`…`𝑎₅`).

Cada marca inferida vira **uma entrada** em `issues` do exercício, com o
trecho entre colchetes num pedaço da linha, para quem revisa achar qual
foi:

```
marcação de subscrito inferida por heurística, não explícita no documento: "2" em ". CaO(s) + H[2]O(ℓ) ⇌"
```

**Na interface gráfica**, a coluna **Problemas** da árvore não concatena as
20 mensagens de um exercício de química: mostra um **resumo**, `20 marcas
de sobrescrito/subscrito inferidas`. É só a **exibição** na árvore
(`summarize_issues`, em `gui_model.py`, lógica pura): `issues` — no domínio
e no JSON — continua com uma entrada por marca, e o **painel de detalhe** do
item selecionado lista as mensagens completas, sem resumo. Só se resume o
que é claramente repetição do **mesmo tipo** de mensagem (hoje, só esta), e
só a partir de **3** ocorrências: com uma ou duas, a mensagem inteira diz
qual trecho é e informa mais que um número. Um exercício com problemas
variados não colapsa numa linha só: cada mensagem diferente continua na
célula, na mesma ordem, e só a repetição vira o resumo, no lugar da
primeira ocorrência (`poucas alternativas detectadas; 3 marcas de
sobrescrito/subscrito inferidas`). O `gui_model` é puro e não importa o
parser, então o começo da mensagem é repetido lá; um teste com o pipeline
de verdade falha se a redação mudar num lado só.

A confiança não muda por isso (ver "Confiança e rastreabilidade"). No
Word gerado, a marca é escrita como `w:vertAlign` de verdade: relido, o
documento gerado tem as mesmas posições, agora explícitas e sem nenhum
issue.

O que a regra deixa na linha, de propósito (é o lado seguro do erro):

- um trecho curto deslocado pouco e **sem** fonte menor — na lista real,
  um `𝑖` de 14 pt deslocado −2 (provavelmente um índice);
- um trecho deslocado **sem tamanho declarado** (herda do estilo), porque
  não há como comparar — na lista real, as aspas de abertura de um crédito.

Um trecho no **preâmbulo** é inferido do mesmo jeito, mas o preâmbulo não
tem `issues`: ali a dedução não fica registrada (na lista FUVEST, nenhum
trecho do preâmbulo foi inferido).

Limitações conhecidas (fixadas em testes, para que mudanças apareçam
como falhas e não como surpresa):

- **Numeração automática do Word (com limites).** Questões numeradas pelo recurso de
  lista do Word não têm o `1.` no texto do parágrafo; `extraction/docx_numbering.py` reconstrói o rótulo
  (`1)`, `a)`, `1.2.`, romano; `w:start`, `w:startOverride`, níveis; `w:numPr` no parágrafo ou no estilo) e o põe no
  começo do texto como se tivesse sido digitado, e o exercício leva o aviso "numeração automática do Word
  reconstruída: confira os números". **Não** são lidos: marcadores (bullet), formatos de outros alfabetos e listas dentro de um modelo de prova.
  Um estilo apontado só pelo nível da lista (`w:lvl/w:pStyle`) numera os parágrafos como o `w:numPr` do estilo, e o
  rótulo numérico simples de um título numerado ("1.", "2)") não é escrito no texto (título é seção, não exercício); "1.1" (capítulo.item, lido como cadeia),
  letras e romanos de níveis ligados a um estilo de título continuam. Não há documento real que prove o ganho: só testes com DOCX construídos por código. Quando a
  numeração não é lida e nenhum exercício aparece, a CLI ainda orienta o usuário com a dica.
- **Uma equação colada ao rótulo da alternativa** (`a)` + equação, sem
  espaço) não é reconhecida como alternativa, como aconteceria com texto
  colado: o rótulo precisa ser seguido de espaço ou tab. Nada se perde
  (a equação fica no enunciado e a numeração incomum é sinalizada).
- **Negrito/itálico vindos do estilo do parágrafo** (um título, por
  exemplo) não são detectados: só a formatação aplicada diretamente ao
  run é lida. Medido na prova real: dos 67 trechos formatados do
  documento, **10** tinham negrito só pelo estilo (`Heading 4`, as linhas
  `QUESTÃO N`) — e todos os 10 eram **marcadores de exercício**, que o
  parser consome, então nenhum conteúdo se perdeu ali. Num documento em
  que o estilo do parágrafo formatasse um enunciado, o destaque sumiria
  em silêncio. O mesmo vale para o tachado e para o sobrescrito/subscrito.
- **Tachado duplo** (`w:dstrike`) não é lido: só o simples (`w:strike`)
  vira `is_strikethrough`. É outro elemento do Word, e o texto chega sem
  tachado nenhum.
- **Texto deslocado** (`w:position`) só vira sobrescrito/subscrito pela
  regra de inferência (seção "Sobrescrito e subscrito sem `w:vertAlign`"):
  trecho curto com fonte menor, ou deslocamento grande. O deslocamento em
  si não é reproduzido no Word gerado — um crédito de fonte que estava
  0,5 pt abaixo da linha sai na linha —, nem o tamanho da fonte.
- **Espaço não separável** (U+00A0) depois do marcador não conta como
  separador: `1.` + U+00A0 + texto não é reconhecido como exercício.
- **Runs adjacentes com a mesma formatação não são fundidos.** O Word
  costuma fragmentar um trecho em vários runs; cada um vira um bloco.
- **A imagem não é interpretada**: os bytes são preservados e a GUI a
  desenha, mas nada lê o que está desenhado nela (uma fração colada como
  imagem continua sem virar texto).
- **Um `w:drawing` que não seja imagem embutida** (gráfico, forma, imagem
  vinculada por `r:link`) não tem arquivo no pacote: o bloco marca a
  posição com `image: null`, sem conteúdo.
- **`w:pict`** (formato antigo de imagem, VML) não é reconhecido como
  imagem.
- O texto de uma caixa de texto entra depois do parágrafo âncora, não na posição visual da caixa.

## Leitura de PDF

Um PDF entra pelo mesmo despacho por extensão do TXT e do DOCX (`run_file`,
`run_pdf`), e chega ao mesmo segmentador e parser pela mesma ponte do DOCX
(`parsing/docx_parser.py`): `extraction/pdf.py` devolve um `RichRawDocument`,
como o extrator de DOCX. Exige o extra `pdfin` (PyMuPDF).

### Licença (AGPL-3.0-or-later) e o PyMuPDF

O **Provarq é AGPL-3.0-or-later**: GNU Affero General Public
License, versão 3 ou qualquer versão posterior. O texto integral está em
`LICENSE`, na raiz (o mesmo de `pipeline/agpl_3_0.py`, conferido por hash), e
o `pyproject.toml` declara `license = "AGPL-3.0-or-later"` (expressão SPDX,
PEP 639; exige setuptools 77 ou mais recente para instalar).

O PyMuPDF — e o MuPDF, que ele inclui — tem licença dupla: GNU Affero General
Public License v3 ou licença comercial da Artifex. Este projeto o usa sob a
**AGPL v3** (decisão tomada, não escondida). A AGPL garante a quem recebe o
programa o direito ao código-fonte correspondente completo dele: os avisos de
terceiros (`src/exercise_formatter/pipeline/third_party.py`) apontam para o
código-fonte do PyMuPDF, do MuPDF e **deste programa**, cujo endereço público
(`PROJECT_SOURCE_URL`) é <https://github.com/thiagosilva7xx/exercise-formatter>; o `packaging/build.py` avisaria se ele
voltasse a ser um marcador.
O texto integral da AGPL v3 vai junto (`pipeline/agpl_3_0.py`, cópia literal
de gnu.org, conferida por hash): no pacote em pasta, em
`LICENSE-AGPL-3.0.txt`; no arquivo único, no fim de `--licenses`.

### Licenças de terceiros

O que entra nos dois pacotes (conferido contra o `PYZ` do build do onedir e o `_internal`, e contra os metadados
das distribuições **instaladas**, e não de memória) e tem **aviso e texto de licença** em
`THIRD_PARTY_NOTICES.txt` (onedir) e em `--licenses` (onedir e onefile):

| Componente | Versão | Licença |
|---|---|---|
| python-docx | 1.2.0 | MIT |
| lxml (com libxml2 e libxslt) | 6.1.3 | BSD-3-Clause (e o `LICENSES.txt` do lxml) |
| Pillow (com brotli, FreeType, HarfBuzz, lcms2, libavif, libjpeg-turbo, libpng, libwebp, OpenJPEG, libtiff, xz, zlib-ng) | 12.3.0 | MIT-CMU (e os textos das bibliotecas, no próprio arquivo) |
| typing_extensions (do python-docx) | 4.16.0 | PSF-2.0 |
| sv-ttk | 2.6.1 | MIT |
| PyMuPDF / MuPDF | 1.28.2 | AGPL v3 (ou comercial da Artifex) |
| Python 3.14 (com Tcl/Tk, OpenSSL, libffi, bzip2 e as condições do runtime da Microsoft) | 3.14.7 | PSF-2.0 (e o `LICENSE.txt` do Python) |
| expat, zlib, libmpdec, Unicode, mimalloc e outros incorporados ao Python | — | os textos da documentação instalada do Python |
| libzstd, liblzma, libtommath (nativas do Python e do Tcl) | — | BSD-3-Clause / domínio público |
| PyInstaller (o carregador) | 6.22 | GPL-2.0-or-later **com exceção** que permite distribuir o programa gerado |
| LibreOffice e fontes (só o onedir) | 26.8.0.3 | MPL 2.0, OFL, Apache, GPL com exceção de fonte… (seção própria) |

Os textos estão em `pipeline/third_party_texts.py`, **gerado** por `packaging/gen_third_party_texts.py` a partir dos
arquivos de licença instalados (`python packaging/gen_third_party_texts.py`; com `--check` só confere). A lista
(`COMPONENTS`) e as exceções justificadas (`DEV_ONLY`: ferramentas de empacotamento, testes e experimentos, como
o `pypdf`, que só confere PDFs nos testes e não entra no pacote) estão em `pipeline/third_party.py`.

**À prova de esquecimento:** `tests/unit/test_third_party.py` falha se uma distribuição instalada no ambiente de
build não tem entrada nem exceção justificada, se a versão instalada difere da dos avisos, se o aviso de
copyright não está no texto da licença, se um texto embutido não está nos avisos, ou se uma dependência de
execução dos extras `docx`, `gui` e `pdfin` (o fecho, pelos metadados) fica sem aviso;
`tests/unit/test_third_party_texts.py` confere os textos embutidos contra os arquivos instalados. Instalou ou
atualizou algo? Rode o gerador e acrescente a entrada (ou a exceção, com o motivo).

**libzstd, liblzma e libtommath:** o texto da licença do **libzstd** (BSD-3-Clause, `_zstd.pyd`, "Copyright (c)
Meta Platforms, Inc. and affiliates") **já está nos avisos**: é a seção "For Zstandard software" do `LICENSE.txt` que a
instalação do Python traz (o texto "python" embutido); o teste confere o texto e o copyright. **liblzma** e
**libtommath** são de domínio público e não pedem texto a reproduzir. O texto do libxml2/libxslt (MIT) vem
referenciado pelo `LICENSES.txt` do lxml, que também está nos avisos.

### Etapas

1. **Recusa antes de extrair.** Um PDF protegido por senha
   (`EncryptedPdfError`), sem texto extraível (`ScannedPdfError`: média de
   menos de 20 caracteres por página, no documento **inteiro** — uma capa com
   pouco texto não conta sozinha) ou inválido (`PdfReadError`) falha com
   mensagem própria, pelo `pipeline/messages.py` de sempre, e código `1` na
   CLI. **Sem OCR.** A senha é verificada antes do "escaneado": um PDF
   protegido também mede 0 caractere por página, por outro motivo.
2. **Ordem de leitura nativa** do PyMuPDF (sem `sort=True`): os produtores bem
   comportados (Word, LibreOffice, Google Docs) gravam o conteúdo na ordem
   lógica, mesmo em duas colunas. Um reagrupamento manual por posição
   horizontal foi avaliado e **não existe em código** — ver as limitações.
3. **Elementos repetidos de página** (`extraction/pdf_page_elements.py`):
   cabeçalho, rodapé, número de página e imagem decorativa saem do fluxo
   antes da remontagem — sem isso, o rodapé colava no fim do enunciado e a
   barra gráfica do cabeçalho virava "imagem do exercício" (numa apostila
   real: 195 imagens decorativas e 65 linhas de rodapé dentro de exercícios;
   depois, 0 e 0). Critérios, **todos** obrigatórios: a ocorrência está
   inteira na faixa de margem (12% de cada borda para texto, 15% para
   imagem); imagem com os mesmos bytes, na mesma faixa, em 3 ou mais páginas;
   linha normalizada (cada número vira `#`) na mesma faixa em metade ou mais
   das páginas e em 3 ou mais; uma linha só de dígitos só é número de página
   se `número − índice da página` for constante; e **nunca** um marcador de
   exercício ou alternativa ("Questão 12" e "Questão 13" normalizam igual).
   **Nada some em silêncio**: o que sai vai para `discarded` do
   `ExerciseDocument` e para o JSON (`discarded_page_elements`: tipo,
   contagem, forma normalizada, um exemplo exato e as páginas; uma imagem
   retirada continua em `images`), para uma linha de aviso na CLI e para a
   linha de status e o detalhe do arquivo na GUI. O invariante de texto para
   PDF (`tests/integration/test_pdf_integrity.py`) confere, em todos os
   fixtures, que o que some do PDF é **exatamente** o que foi registrado.
4. **Remontagem de parágrafo** (`extraction/pdf_reflow.py`), uma etapa própria:
   dentro de cada bloco do PyMuPDF, uma linha só termina o parágrafo se
   termina em pontuação final ou se a próxima linha começa como exercício ou
   alternativa (`exercise_formatter/patterns.py`, o mesmo módulo do parser).
   Sem a segunda condição, alternativas digitadas sem linha em branco entre
   elas se fundiam numa linha só (29–57% dos marcadores perdidos nos PDFs da
   investigação); com ela, zero.
5. **Negrito e itálico pelo nome da fonte** de cada trecho ("Bold"/"Italic").
   Num trecho de fórmula (abaixo), nenhum dos dois: o nome de uma fonte de
   matemática quase sempre contém "Italic", e numa apostila real **todos** os
   695 trechos "itálicos" eram fórmula.
6. **Imagens**: cada imagem (bloco de imagem do PyMuPDF) vira um `ImageBlock`
   de verdade, na posição em que aparece — foto ou fórmula colada como
   imagem, sem distinção, como no DOCX. Uma imagem com máscara de
   transparência (SMask) é composta com ela e sai como PNG com alfa: a forma
   de uma fórmula colada costuma estar só na máscara, sobre uma base preta
   uniforme ("1 km" saía como um retângulo preto). A deduplicação usa imagem
   e máscara; o tamanho de exibição vem da posição na página, em EMU.
   Os bytes originais ficam quando o Word os aceita (PNG, GIF, BMP, TIFF,
   JPEG com JFIF ou Exif — a mesma tabela do `python-docx`). JPEG com o
   marcador da Adobe, JPEG CMYK e formatos raros (JPEG 2000) viram **PNG, sem
   perda**: num PDF real, 28 JPEG Adobe derrubavam a exportação para o Word. A
   conversão decodifica a imagem **pelo objeto do PDF**, que diz o espaço de
   cor — nesse mesmo PDF, os JPEG "em tons de cinza" eram o canal preto de um
   CMYK, e lidos pelos bytes soltos saíam invertidos. Uma imagem que não se
   deixa converter fica só com a posição (sem bytes), e o exercício recebe um
   aviso e confiança média — a exportação não cai.

### Enunciados e soluções

Um roteiro de LaTeX traz a lista de enunciados e, depois, a das soluções, com
a numeração recomeçando em 1 e o mesmo formato "Exercício N.": os exercícios
das duas entravam na mesma lista (53 num roteiro de 27 páginas que tem 12
enunciados e 12 soluções, mais marcadores falsos). Agora cada exercício tem
`kind` (`ExerciseKind`: `statement`, `solution`, `undefined`; o padrão é
`statement`), decidido por **sinais estruturais** — nunca por uma palavra solta
no meio de um enunciado ("determine uma solução" não dispara nada):

- **Título de seção** (`RawParagraph.is_title`, só PDF): um bloco curto (até
  160 caracteres), isolado, todo em negrito — com a fonte maior que a do corpo
  (15% ou mais, como a caixa de título do LaTeX), ou, no tamanho do corpo,
  sem os dois-pontos de um rótulo ("Resposta:"). A **palavra final** decide, sem
  acento e sem diferenciar maiúsculas: Soluções, Solução, Gabarito, Resolução,
  Resoluções, Respostas abrem a seção de soluções; Enunciados, Exercícios,
  Questões, Problemas, Lista, a de enunciados — então "Exercícios – Soluções" é
  de solução, e "Exercícios – Enunciados", de enunciado. O tipo vale dos
  exercícios que vêm depois do título até o próximo título que mude o tipo.
  Um marcador em negrito ("Exercício 5.") nunca é título.
- **Numeração que recomeça**: sem título que mude o tipo, um "1." que vem
  depois de uma sequência crescente (o anterior era 3 ou mais) e que abre uma
  página é indício de outra lista: `undefined`, com aviso e confiança média
  no máximo, até o próximo título. Só PDF (precisa de página).
- **Regiões** (`Region.exercise_kind`) herdam o tipo do exercício a que
  pertencem, pela posição.

Nada é descartado: o JSON traz todos. A **seleção** é que muda: na interface, a
solução vem **desmarcada** em "Incluir" (o usuário pode marcá-la), e a coluna
"Tipo" mostra "(solução)" ou "(indefinido)"; o indefinido vem marcado. Na CLI,
o `.docx` e o PDF deixam de fora as soluções, com um aviso na saída de erro
(`--solutions` as inclui; o JSON não muda).

**Os títulos saem do texto dos exercícios.** O título de seção e o texto de abertura que
vem depois dele (o roteiro tem duas páginas de teoria entre o fim das soluções do
encontro 1 e os enunciados do 2) ficavam no fim do último exercício antes dele. Agora
são uma `Section` (`ExerciseDocument.sections`; no JSON, `sections`): `title`,
`page`, `kind` (o tipo de exercício que o título abre, ou `null`), `blocks` (o texto de
abertura, até o próximo exercício, formatado como o preâmbulo), `position` e
`issues` (os avisos da leitura sobre esse texto, como em `preamble.issues`). O
exercício termina onde o título começa; nada se perde, e preâmbulo, exercícios e
seções ladrilham o texto do documento. Quais títulos abrem seção:

- dentro de um exercício, um título (como acima) **com palavra de seção** ou de **fonte maior
  que a do corpo**, depois do qual não vem alternativa: com alternativas depois, é
  uma linha em destaque do próprio exercício ("Observe o gráfico"), e fica. Uma linha
  em negrito no tamanho do corpo e sem palavra de seção, num enunciado discursivo,
  também fica;
- no preâmbulo, só com palavra de seção (o título de uma prova, no topo, é do
  preâmbulo): ele termina antes do título, e o texto de abertura vai para a seção;
- um marcador em negrito ("Exercício 5.", "a) ...") nunca é título.

Limitações: um DOCX não tem a detecção (não há tamanho de fonte nem caixa de título
nele) e não tem seções.

**Números de fração não abrem exercício.** Uma linha curta que parece o marcador de um
exercício ("81.", "100.", "5.") pode ser o denominador de uma fração, o numerador, ou o
radicando de uma raiz: o texto sozinho não distingue. A geometria distingue
(`pdf_regions.formula_fragment_lines`): a linha começa com um marcador **só de número**
(o resto da linha pode ser prosa, como em "100. Assim, ...") e há uma **barra curta**
junto dele, em cima ou embaixo (a barra da fração ou o traço do radical: fina, da
largura do número, não a régua que separa os exercícios); ou a linha é **só** o número,
está dentro da caixa de uma região de fórmula e **empilhada** com outra peça
centralizada sobre ela (deslocada na vertical, de largura comparável); ou vem logo
depois de um sinal de raiz. Um item de gabarito ("25. a) A(1, 1)"), alinhado à esquerda e
com texto depois do número, continua marcador mesmo dentro de uma região de fórmula (a
primeira versão da regra o engolia: os PDFs de validação mostraram). Essa linha não abre
exercício: o texto dela fica no exercício em que está (nada se perde), que ganha um aviso
("N linha(s) só de número ... é(são) parte de uma fração") e confiança média; no
preâmbulo e numa seção o aviso vai para `issues`. No roteiro de validação isso tirou 5 falsos
exercícios: 53 viraram 48 (24 enunciados e 24 soluções, antes 24 e 29).

Limitações: a regra olha o desenho. Um rótulo de lista "1." numa tabela de coluna
estreita, com a borda da célula logo acima ou abaixo dele, pode ser tomado por fração (o
aviso fica, e o rótulo não abre exercício); e uma fração desenhada sem barra vetorial (a
barra como parte de um glifo), fora de uma região de fórmula, não é percebida. Um Word
exportado e relido não tem geometria: o "81." volta a abrir exercício (o teste de varredura
fixa os dois a mais do fixture).

**Sobrescrito e subscrito, pela geometria** (`extraction/pdf_scripts.py`). Um PDF não tem
"sobrescrito": tem um trecho menor, com a linha de base deslocada ("an+1" no lugar de a com
n+1 embaixo; "3n−1" no lugar de 3 com n−1 em cima). Um trecho é **sobrescrito** quando tem
até 80% do tamanho da base e a linha de base dele está acima da dela (ao menos 10% do
tamanho da base), e **subscrito** quando está abaixo (`SCRIPT_SIZE_RATIO`,
`SCRIPT_MIN_SHIFT`, `SCRIPT_MAX_GAP`: valores olhados em exemplos sintéticos e no
roteiro). A base é o trecho colado à esquerda; nada é script sem ela: o primeiro trecho
de uma linha (o número de uma nota de rodapé, o de uma página), o que vem logo depois
do marcador de exercício ou de alternativa ("a) ¹"), depois de um espaço ou de um
operador (o "3" pequeno depois de "=" é o numerador de uma fração em corpo pequeno), e
uma linha girada ficam na linha. O resultado é o `vertical_align` que o DOCX já tinha
(`baseline`, `superscript`, `subscript`, sempre presente no JSON), e o Word gerado
aplica `w:vertAlign`; o PDF, que sai do Word, herda. Cada exercício com trechos assim
recebe **um** aviso ("posição de subscrito/sobrescrito inferida pela geometria (PDF) em N
trecho(s), ex.: ...") e confiança média; no preâmbulo e numa seção o aviso vai para
`issues`. Limitações: o sobrescrito depois de um operador ou de um espaço (a^{...} após
"(" ou de um número de base com espaço) não é percebido, e o "◦" de grau em fonte de
matemática é marcado como sobrescrito.

### Os dois regimes de equação

- **DOCX**: a equação é um objeto (Office MathML). Vira um `EquationBlock`
  **opaco** — o XML guardado tal e qual, reinjetado no Word gerado. Nada é
  convertido, e o texto da equação não é lido.
- **PDF**: não existe objeto de equação, só desenho. Uma fórmula chega como
  **texto** numa fonte de matemática (CambriaMath, STIX, Latin Modern Math,
  CMMI/CMSY/CMEX do LaTeX; Symbol só com algum símbolo visível) ou com
  caracteres do alfabeto matemático do Unicode (U+1D400–U+1D7FF) em qualquer
  fonte — ou como **imagem**.
  - Como texto, ela **continua `TextBlock`, legível** — pode estar quase
    certa —, mas cada trecho gera um aviso no exercício (`trecho em fonte
    matemática — extração de PDF não garante ordem nem correção de
    fórmulas, revisar manualmente: "..."`) e **rebaixa a confiança para
    média**. O risco aqui não é faltar conteúdo, é o conteúdo estar errado e
    parecer certo: "320 m/s" sai como "320 m s⁄" (barra de fração no lugar de
    "/"); "cm/s", como "𝑐𝑚𝑠". É diferente do sobrescrito/subscrito inferido
    do DOCX, que só sinaliza, sem mexer na confiança. Uma fórmula grande gera
    dezenas de avisos (96 num exercício real); a coluna Problemas da GUI os
    resume (`96 trechos em fonte matemática (revisar as fórmulas)`), e
    `issues`, o JSON e o painel de detalhe continuam com todos.
  - Como imagem, é um `ImageBlock` como outro qualquer, e o exercício
    recebe o aviso de imagem (confiança média).
  - Agrupada numa **região**, ela é recortada da página — ver abaixo.

### Zero perda: o verificador

`python experiments/zero_perda.py SAIDA.json ARQUIVO...` (só leitura; `EF_SRC` aponta para outra árvore `src`, para
comparar antes e depois) confere, por arquivo, que nenhum caractere some nem aparece sem registro. Num PDF, a
camada 1 compara os caracteres das linhas das páginas (menos as retiradas como elementos repetidos, que ficam
registradas) com o texto do fluxo mais o das regiões display; a camada 2 compara o fluxo com o texto dos
exercícios, do preâmbulo e das seções. Cada diferença é **(a)** uma transformação esperada e registrada em issue
(código de controle → U+FFFD ou texto restaurado por tabela T1, barra de negação → relação negada, quadro-negro da
MSBM) ou **(b)** um defeito. Nos 16 PDFs de validação e em 20 DOCX (reais e fixtures): 0 defeitos.

Para um PDF, o verificador dá também uma **segunda métrica**, `orfas`: as **linhas órfãs na saída**. Uma linha órfã é
uma linha curta (até 3 caracteres: dígito, letra, sinal, com a pontuação de fechamento) logo abaixo do texto de outra,
num bloco à parte (`extraction/pdf_orphans.py`) — quase sempre o denominador de uma fração, um expoente ou um índice
que ninguém juntou ao texto. `candidatas` são as que a geometria aponta; `na_saida`, as que saíram como parágrafo
próprio; `avisadas`, as que a leitura marcou e o parser levou para um aviso do exercício (confiança média: «linha curta
abaixo da linha anterior pode ser parte de uma fração ou expoente: confira»). `itens` as lista (página, a órfã e a linha
de cima), para classificar: fração, expoente/índice, item legítimo ou outro. A fração que o detector (`pdf_fractions`)
reconstrói não é órfã: o denominador entra na linha do numerador. Ele reconstrói, além do `a/b` de peças curtas, a que
tem **expoente ou índice** no numerador (`kx²`, `D₁`: no Word, `m:sSup`/`m:sSub` dentro de `m:num`; em «só texto»,
`kx²/2`), a que tem a **pontuação de fechamento** na linha do denominador (o PyMuPDF põe o `).` de "(E = kx²/2)."
junto do `2`) e a que está **dentro de uma fórmula inline** que resolveu bem (`Region.inside`).

**A fração achada pela barra** (`extraction/pdf_fraction_bars.py`) cobre o que as peças curtas não cobrem: numerador e
denominador de qualquer tamanho, como `(xA + xB)/2`, `D₁/D`, `|D|/2`. Ela parte do traço horizontal fino do
`get_drawings` (altura até 1,2 pt, comprimento de 3 a 200 pt): o **numerador** são as palavras de uma linha dentro da
extensão do traço e logo acima dele, o **denominador**, as de uma linha logo abaixo (mais a pontuação de fechamento
que o PyMuPDF põe nela); as duas peças se centram no traço, e ele tem a largura da maior. Exige texto **acima e
abaixo**; não é fração o sublinhado, a régua de resposta e o traço do radical (texto de um lado só), a linha de
tabela (traços verticais nas pontas, ou uma pilha de traços iguais), a linha de baixo que passa da extensão do traço,
a célula de texto corrido (mais de 11 letras por peça), o marcador de item e as linhas já numa região em destaque ou
figura. Os expoentes e índices ficam no texto das peças: em Unicode quando existe (`kx²`, `D₁`) e como `^{…}`/`_{…}`
quando não (o índice `A` de `xA`); o Word os escreve como `m:sSup`/`m:sSub`.

O denominador entra na linha do numerador (some a linha solta). Se as peças **resolveram bem**, a fração é uma região
com `fraction`: `m:f` no Word, `(xA + xB)/2` em «só texto» (parênteses quando há mais de um termo), recorte da
linha em «imagens»; e a fórmula inline que só era «não resolvida» por causa da estrutura empilhada passa a resolvida,
porque a fração a explica. Se **alguma peça não resolveu** (U+FFFD, símbolo sem mapeamento, peça de fonte de
matemática), a fração **não** é reconstruída: a linha inteira vai como imagem (a fórmula inline que a contém, ou uma
nova), também no modo automático, com o aviso de fórmula não resolvida. Uma linha que mistura o denominador de uma
fração com o numerador da seguinte (`x/p + y/q` numa linha só) não é separada com segurança e fica só com o aviso de
linha órfã.

Uma linha só de número com ponto ("1.") no **topo de uma página**, depois de uma frase que parou no meio ("...do
Encontro"), é o fim da frase: ela se junta ao parágrafo anterior. Antes virava um exercício falso, que o Word
renumerava pela posição ("8." no lugar do "1."): o dígito original sumia e outro aparecia (C5 - TEORIA).

### Limitações conhecidas (PDF)

Resumo; o detalhe, com o que cada teste mede e o que não mede, está em
[`docs/limitacoes-conhecidas.md`](limitacoes-conhecidas.md):

- figuras e fluxogramas vetoriais complexos podem sair **aproximados** (recorte com uma parte a mais ou a menos; a posição de uma
  figura ao lado do texto é aproximada, e o exercício recebe o aviso «figura ao lado do texto: posição aproximada, confira»);
- duas frações na mesma linha, com o denominador de uma e o numerador da outra (`x/p + y/q`), ficam só com o aviso de linha órfã;
- versos de poema em blocos consecutivos podem sair unidos numa linha;
- a suíte e o verificador de zero perda medem as regras e a ausência de perda de texto, **não** se o recorte ou a posição de uma
  figura complexa são os que o autor queria.

### Recortes de região (fórmulas e figuras)

A fórmula de um PDF do LaTeX sai do PyMuPDF em pedaços (numerador, traço e
denominador em linhas separadas: "an+1", "n + 1" numa linha e "n" na outra),
e um desenho vetorial (TikZ, figura do Word) não sai: ficam só os rótulos
dele, soltos como parágrafos ("r1", "P", "(i)"). A fidelidade, nesta
versão, vem de **recortar a imagem da região do PDF original** — sem OCR,
sem gerar LaTeX e sem dependência nova (só o PyMuPDF). A geometria fica em
`extraction/pdf_regions.py`, sem PyMuPDF; o recorte, em `extraction/pdf.py`
(200 dpi, com teto de 4000 px no lado maior; em tons de cinza quando o
recorte não tem cor, sem perda; PNG, ou JPEG de qualidade 95 acima de 2 MiB;
duas regiões desenhadas iguais são uma imagem só). O pedaço de uma linha de
fora da região que entra no recorte (a ponta das letras da linha de cima, a
pergunta encostada numa figura) é pintado de branco na imagem — o texto dela
continua no fluxo —, a menos que toque a região.

- **Fórmulas.** As linhas do PyMuPDF que se sobrepõem na vertical e estão
  perto na horizontal formam uma **fileira** (uma linha visual, com as peças
  empilhadas de uma fração dentro dela; a fileira estreita dos limites de um
  somatório entra na de cima). Uma fileira com matemática (a detecção de
  sempre: fontes de matemática, o alfabeto matemático do Unicode, Symbol
  com símbolo visível — e a romana do TeX, CMR, quando ela não é a fonte do
  texto corrido) é **display** se não tem prosa, se tem ao menos 80% dos
  caracteres em matemática, ou se está recuada, isolada e com metade em
  matemática: o recorte **substitui** o texto, no lugar dele, e fileiras
  display seguidas (um bloco de equações alinhadas) são um recorte só. É
  **inline** se é matemática no meio da prosa, com peças empilhadas ou ao
  menos 8 caracteres de matemática: o texto **fica** (com o aviso de fonte
  matemática de sempre), e o recorte da linha inteira vai só para o JSON e
  para a opção "imagens" da saída. O marcador que abre a fileira
  ("Exercício 10.", "a)") fica fora do recorte e, no display, como texto
  antes da imagem — sem ele o parser perderia o exercício ou a alternativa.
  Os traços finos que cruzam a região (barra de fração, traço de raiz) e os
  da caixa em volta dela (uma resposta emoldurada, a até 6 pt) entram no
  recorte.
- **Figuras.** Os desenhos da página são agrupados por proximidade, e
  partes lado a lado ou empilhadas, sem prosa no vão, são uma figura só (os
  três triângulos de palitos, as fileiras do Conjunto de Cantor). Os
  rótulos — curtos, dentro dela ou colados a ela sem ser pedaço de uma
  frase, ou uma linha inteira dentro dela, ou uma linha de até 32 caracteres colada ao lado dela,
  na altura dela, que não termina uma frase nem é marcador ("hoje: juntas, 30 anos", ao lado de
  duas figuras) — **saem dos parágrafos** e ficam no texto da região; um rótulo que pareceria fórmula ("C1") é da figura. A
  figura entra no lugar do primeiro rótulo, ou antes da primeira linha
  abaixo dela — **na mesma coluna**: numa página de duas colunas (reconhecidas
  pela margem esquerda de dois grupos de linhas de corpo, `page_columns`), a
  figura da coluna da direita não vai para antes da primeira linha abaixo dela na
  ordem nativa do PyMuPDF (que é da coluna da esquerda); sem linha abaixo na coluna,
  vai depois da última linha da coluna que está acima dela, e só uma figura da largura
  da página (ou numa página de uma coluna) segue a ordem nativa, como antes.

  **Onde a figura ancora** (`extraction/pdf_units.py`): só em **fronteira de parágrafo**, nunca dentro de um. Uma
  figura **ao lado** do texto (linhas que se sobrepõem a ela na vertical, em faixas horizontais disjuntas — a figura
  do pêndulo à direita dos itens A e B) entra depois do **último parágrafo que tem uma linha ao lado dela**
  (`lateral_lines`), antes do próximo marcador; o exercício recebe o aviso «figura ao lado do texto: posição
  aproximada, confira» (confiança média, `Region.beside_text`). Nas outras, se a linha de baixo que ancoraria a
  figura é a do meio de um parágrafo, a figura vai para antes do começo dele ou depois do fim, o que estiver mais
  perto. O parágrafo é o que a remontagem entregaria, e **um bloco que continua o anterior é o mesmo parágrafo**: o
  PyMuPDF põe num bloco só as linhas de mesmo recuo, e o item "A) …" (primeira linha, com o rótulo) e as linhas
  recuadas dele saem em dois blocos. Eles se unem (`continuation_joins`) quando a de cima não termina em pontuação
  final, a de baixo começa por minúscula, as fontes têm o mesmo tamanho, o vão é de linha de texto, o recuo é de até
  30 pt e a linha de cima chega à borda direita **local** (a das linhas dos dois blocos: a faixa de texto reduzida
  pela figura ao lado, e não a da coluna inteira) a menos de 8 pt. Uma linha curta de verdade ou uma maiúscula
  na continuação não se unem. Não são
  figura: o que a fórmula já usou, os **elementos de página da faixa de margem**
  (filetes e faixas de cabeçalho e rodapé, e os desenhos que estão **inteiros** na
  faixa — os ícones de navegação; um desenho que começa na faixa e passa dela não perde
  as bordas), o fundo de um slide, um filete de lado a lado da página, as **molduras**
  (forma fechada com um trecho de texto dentro, em que os outros desenhos ocupam menos de
  15% — caixas de título, faixas, balões só de contorno, selos numerados — e os enfeites
  dentro delas; uma forma **preenchida e compacta** com texto — a lousa, a etiqueta de
  preço, o quadro com moldura, o mostrador de um relógio — é **parte da figura**, e não
  moldura: área entre `FRAME_FIGURE_MIN_AREA` (1200 pt²) e 25% da página, proporção até
  `FRAME_FIGURE_MAX_ASPECT` (4 para 1), no máximo `FRAME_FIGURE_MAX_WORDS` (1) palavra de
  texto dentro — duas palavras ou mais é um quadro de texto, que continua moldura ("Sem
  pressa / Cada bloco depende do anterior") — e até `FRAME_FIGURE_MAX_PIECES` (4) delas num
  grupo: mais que isso é uma tabela de células), uma moldura em quatro traços em volta de texto (`\boxed`),
  sublinhados (mesmo desenhados em pedaços), um traço só, um ponto ou um
  ícone (lado maior abaixo de 12 pt), um retângulo sozinho, uma caixa com
  mais de 120 caracteres de prosa, e o que já é imagem do PDF. Uma moldura
  pequena encostada numa figura (o nó numerado de um diagrama) é dela. Uma
  grade de retas com texto dentro é marcada como **possivelmente tabela**. O texto de dentro
  de um desenho que **não** virou figura (uma moldura, uma tabela de células, uma faixa de
  margem) com duas linhas ou mais **fica como texto** — nada some — e o exercício recebe o
  aviso "texto possivelmente pertence a figura vetorial não reconhecida" (confiança média).
- **Frações empilhadas em fonte comum** (`extraction/pdf_fractions.py`). Uma fração digitada num
  editor de texto — as alternativas `4`/`10`, `4`/`9` de uma lista de revisão — chega do PDF como
  duas peças, o numerador no fim da linha da alternativa ("a) 4") e o denominador numa linha à
  parte, menor, embaixo, saindo como "a) 4" e, num parágrafo separado, "10". A regra é
  geométrica e independe da fonte: o denominador é uma linha curta (até 6 caracteres, sem
  pontuação final: "81." é marcador, não denominador) e não maior que a linha do numerador, que
  é uma palavra curta dela; os dois são centralizados um sobre o outro (os centros diferem no
  máximo 25% da maior largura), com o centro do denominador de 0,3 a 0,9 alturas abaixo — duas
  linhas de texto seguidas ficam bem mais longe — ou até 1,4 se uma barra (um traço horizontal
  curto) os separa; uma pilha de três peças (uma lista de números) e um numerador com dois
  denominadores possíveis não são fração. A fração vira uma **região inline** (`Region.fraction`
  = numerador e denominador): o denominador entra na linha do numerador, o texto das duas peças
  **fica no fluxo e no JSON** (zero perda), e o Word recebe uma **fração nativa** (OMML, `m:f`), que
  o Word edita e o LibreOffice desenha empilhada no PDF (teste de fumaça em
  `tests/integration/test_fractions_libreoffice.py`); em "fórmulas: só texto" sai `4/10`, e em
  "imagens", o recorte da fração. O exercício recebe a issue "N fração(ões) empilhada(s) em fonte
  comum reconstruída(s)…" com confiança média.
- **Zero perda e rastreabilidade.** O texto de cada região fica nela
  (`Region.text`, no JSON e como texto alternativo da imagem no Word). Toda
  troca de texto por imagem gera um aviso no exercício, com a contagem, e
  confiança média ("N fórmula(s) exibida(s) como recorte…", "N figura(s)
  vetorial(is) recortada(s)…", e "região vetorial possivelmente tabela…"); um
  recorte não conta como "imagem não lida". O invariante de texto do PDF
  conta o texto das regiões junto com o do fluxo, exato por caractere.

**Ponto de extensão: equações editáveis.** Cada recorte de fórmula tem, no
domínio (`domain/models.Region`) e no JSON, `alt_text` (o texto extraído) e
`latex`, que nesta versão é sempre `None`. Uma camada futura de
reconhecimento (recorte → LaTeX → equação do Word) preenche `latex` a partir
de `image` e `bbox`, e a saída passa a escrever a equação no lugar do
recorte quando o campo existir — sem mudar o resto do modelo. Nada disso
está implementado: nem interface, nem reconhecimento.

**Invariante: toda região planejada sai uma vez só.** Uma região display entra no fluxo ancorada numa linha da
página (antes dela, depois dela, no lugar dela ou no fim da página). Uma figura pendurada depois de uma linha que
virou fórmula em destaque sumia, e uma figura com rótulos no fim da coluna direita, sem linha abaixo nela, era
agendada antes de uma linha da coluna esquerda; os dois foram corrigidos. Como rede de segurança, a região que
ninguém emitiu (a linha dela foi retirada, por exemplo) sai no fim da página, **marcada** (`ImageRun.out_of_place`),
e o exercício avisa ("fórmula ou figura recortada do PDF saiu no fim da página, fora do lugar…", confiança média).
Nos PDFs de validação (408 regiões display) nenhuma precisou dela. Uma fração só nasce de uma palavra que não é o
número de um marcador: "Questão 1" seguida de uma peça curta embaixo do "1" não vira "1/2".

### Símbolos de fórmula: o que a leitura recompõe e o que ela avisa

Um PDF de LaTeX desenha alguns símbolos em pedaços, e a extração de texto os
entrega como se fossem texto comum:

- **Negação.** Em LaTeX, `\neq` é `\not` seguido de `=`: a barra é um caractere de
  largura zero (U+0338, da CMSY10) escrito **antes** da relação. Combinante,
  ela se prendia ao símbolo da frente, e "q ≠ 1" saía "q̸ = 1". Agora a barra,
  numa fonte de matemática, some e a próxima relação (pulando espaços, mesmo
  noutro trecho da linha) vira a negada — `=` → `≠`, `<` → `≮`, `>` → `≯`, `≤` → `≰`,
  `≥` → `≱`, `∈` → `∉`, `∃` → `∄`, e `⊂ ⊃ ⊆ ⊇ ≡ ≈ ∼ ≃ ≅ ∣ ∥ ≺ ≻ ⊢` —; a barra é do caractere que vem
  **depois**: se esse não está na tabela, ela **não** passa para a relação que a precede (`f(x) = ̸∃` não vira
  `f(x) ≠ ∃`) e fica no lugar, e o trecho de fonte de matemática, sempre avisado, a cobre; só se nada vem depois
  dela é que a barra escrita depois da relação, colada a ela, a nega; sem relação perto, a barra fica. É a
  única troca de caractere por regra: o texto das regiões recortadas é
  recomposto do mesmo jeito.
- **Quadro-negro da MSBM10** (AMS): o "R" desta fonte é o glifo ℝ, e saía "R".
  As maiúsculas viram ℂ ℍ ℕ ℙ ℚ ℝ ℤ e as outras letras do alfabeto matemático.

**Todo caractere de fonte de matemática gera aviso e confiança média.** A auditoria
do roteiro de LaTeX de validação (27 páginas) achou 2.976 caracteres de fontes
de matemática que chegavam ao texto sem aviso — 2.845 da romana do TeX (CMR: os dígitos,
"=", "+" e parênteses de uma fórmula), 123 da MSAM10 ("⩾", "⩽") e 8 da MSBM10 ("R")
—, porque a detecção só conhecia a CMMI, a CMSY e a CMEX. Agora vale para a classe
inteira: as famílias do AMS (MSAM, MSBM), do Euler, de símbolos do LaTeX (WASY,
STMARY, LASY, RSFS, TXSY, PXSY...), e as de texto do Computer Modern (CMR, CMBX,
CMTI, CMSL, CMSS...) **quando o corpo do documento não é Computer Modern** (num
LaTeX com o corpo padrão, a prosa inteira é CMR, e só as fontes de matemática
de verdade valem; a máquina de escrever, CMTT, é sempre texto). O preâmbulo, que
não tem confiança, ganhou `issues` (no JSON, `preamble.issues`): uma contagem de
trechos em fonte de matemática, de caracteres trocados, de fórmulas e figuras
recortadas.

Limitação: as peças da CMEX10 (a soma "X", os radicais "p", "s", as chaves) saem
como a letra do código, com aviso, e não como o símbolo.

**Ligaturas, aspas e travessões de fontes TeX T1 sem ToUnicode.** Um LaTeX com fontes de
bitmap (Type3 do dvips, sem nome de família e sem ToUnicode) deixava a "fi" de "confira", as
aspas e o travessão como U+FFFD: o PyMuPDF não tem como traduzir os códigos abaixo de 0x20.
A leitura **restaura** esses códigos pela tabela da codificação T1 (`T1_CODES` em
`extraction/pdf.py`: aspas duplas 0x10 e 0x11, `„` 0x12, `«` e `»` 0x13 e 0x14, travessão
curto e longo 0x15 e 0x16, e as ligaturas ff, fi, fl, ffi, ffl em 0x1B a 0x1F; a ligatura
sai em **letras** ("fi"), e não no "ﬁ" do Unicode, para o texto continuar pesquisável).
Só se o documento **mostra que é T1**: uma fonte Type3 sem ToUnicode, com glifos nomeados pelo
código ("a233") e com códigos a partir de 0xC0 (as letras acentuadas prontas; o OT1 só tem 128
códigos), e então a tabela vale para as fontes dvips do documento todo. Confirmado no
C5 - TEORIA olhando o PDF cru: 0x10 e 0x11 desenham “ e ”, 0x15 e 0x16 – e —, 0x1C o "fi" (a
largura é 1,11 da do dígito, a do "fi" do Computer Modern); os demais códigos da tabela são
os do T1, não vistos nesse documento. Cada exercício com texto restaurado recebe **um** aviso
("N caractere(s) restaurado(s) por tabela de fonte (T1): fi x3, — x1") e confiança média; o
texto original de uma linha retirada (cabeçalho repetido) continua registrado como estava.
Sem a evidência, ou para um código fora da tabela (os acentos soltos 0x00 a 0x0C, por
exemplo), o U+FFFD e o aviso de antes continuam. Limitações: o OT1 das fontes Computer
Modern **nomeadas** (CMR10 etc.) não precisou de tabela (nenhum dos PDFs de validação deixa
U+FFFD nelas) e não foi implementado; o apóstrofo e a aspa simples do T1 são os códigos
ASCII 0x27 e 0x60, que o PDF já traz como texto, e não são trocados; a classificação é por
documento, não por fonte.

### Limitações conhecidas da leitura de PDF

Medidas nos PDFs de validação (reais e próprios, que não entram no
repositório) e, quando possível, fixadas em teste
(`tests/unit/test_pdf_known_limitations.py`,
`tests/integration/test_pdf_producers.py`):

- **Coluna**: só a ordem nativa do PDF, sem reagrupamento por posição. Um
  produtor que grave o conteúdo fora da ordem lógica produz texto fora de
  ordem. O **Word** pinta as imagens de uma página depois de todo o texto
  dela: uma figura no meio do enunciado cai no fim da última alternativa da
  página — não some, mas muda de lugar (o LibreOffice a deixa no lugar).
- **Exercícios sem conteúdo ou só com subitens**, num roteiro de LaTeX, são de três
  tipos, todos com aviso (`enunciado vazio`, confiança baixa): "Exercício 5."
  sozinho na linha com os subitens (a), (b), (c) abaixo (um exercício de partes, sem
  enunciado comum); um "81." ou "100." — o denominador de uma fração em linha
  própria, lido como marcador de exercício (junto com "numeração fora de
  sequência"); e o exercício só de imagem (o aviso da imagem ou da fórmula recortada).
  Os dois últimos são falsos exercícios de uma fórmula em linha fragmentada, e a
  reconstrução da fórmula em linha é trabalho futuro. Todo U+FFFD tem aviso —
  o que a leitura troca, o que o próprio MuPDF devolve para um glifo sem Unicode, e
  o que está no texto de uma região recortada (não está no fluxo).
- **Texto de região display (fórmula em destaque ou figura)** com U+FFFD ou com caracteres restaurados por tabela
  de fonte: ele fica no JSON e, com `--math text` ou `--no-figures`, no lugar da imagem; o exercício avisa
  (confiança média) nos dois casos. Em modo imagem a troca é irrelevante, e a fórmula inline, cujo texto já está
  no fluxo, não é contada duas vezes.
- **Caractere que o XML não admite em TXT e DOCX** (``, ``...): o gerador de Word o troca por U+FFFD, e agora
  o exercício avisa na leitura, com a mesma mensagem e confiança média (um `` entre exercícios é espaço, é
  aparado e não gera aviso).
- **Símbolo de fonte sem mapa**: uma fonte sem `ToUnicode` cujo código não
  tem nome de glifo conhecido sai como caractere de controle, que o XML do
  Word proíbe. A leitura troca cada um por **U+FFFD** (�) e o exercício recebe
  um aviso com a contagem ("N caractere(s) não mapeado(s) pela fonte,
  substituído(s) por �") e confiança média; o símbolo em si — marcador de
  lista, sinal, peça de parêntese alto — se perde. Medido em três documentos
  de validação (100 ocorrências: SymbolMT do InDesign, CMEX10 do LaTeX, Type3
  do pdfTeX): uma tabela fixa por fonte resolveria só 34 a 63 deles, e as
  peças de delimitador alto não se remontam em texto
  (`experiments/pdf_controle`). O gerador de Word também troca, como rede de
  segurança, qualquer caractere proibido que chegue de outra origem (um `\f`
  de TXT, por exemplo) — esse, sem aviso no exercício.
- **Recortes de região** (ver "Recortes de região"):
  - **Fórmula inline: texto, ou imagem se o texto não resolveu bem.** No modo
    automático, a fórmula no meio da prosa continua como texto quando "resolveu
    bem" (os sub/sobrescritos pela geometria já saem corretos: "a" com "n+1"
    embaixo) e vai como a **imagem da linha inteira** (sem o marcador) quando o
    texto dela não é confiável. O critério, por região (`Region.unresolved`, no
    JSON; vazio = resolveu bem): **U+FFFD** no texto (um código que a fonte não
    mapeia, como os parênteses grandes), **estrutura empilhada** (numerador e
    denominador, ou os limites de um somatório, em linhas separadas),
    **peça de fonte matemática** (a soma, os radicais e as chaves da CMEX10, que
    saem como a letra do código) ou **símbolo sem mapeamento** (uso privado do
    Unicode em fonte de matemática). O texto original continua no JSON
    (`regions.*.text`) e como texto alternativo da imagem; cada troca é um aviso
    no exercício ("N fórmula(s) inline com texto não resolvido [motivos]") com
    confiança média (preâmbulo e seção levam o aviso em `issues`). `--math text`
    nunca troca; `--math images` troca toda fórmula inline, resolvida ou não.
  - **Moldura em volta de uma fórmula.** Uma caixa de resposta (um contorno retangular sem
    preenchimento, o `box` do LaTeX ou uma caixa do Word: `Drawing.boxed`) que **cerca só
    a fórmula** (nenhuma outra linha de texto tem o centro dentro dela, e ela passa da
    fórmula por no máximo 12 pt) entra no recorte (`Region.frame` = `included`, também no
    JSON); como o texto perde a moldura, uma fórmula inline com moldura cai para a
    imagem da linha no modo automático (motivo "moldura em volta"). Se a moldura cerca a
    fórmula **e mais texto**, não é simples: o recorte não muda, e só o aviso fica
    (`not_simple`: "fórmula(s) dentro de uma moldura que cerca mais que a fórmula"). Uma
    tarja preenchida (fundo) ou uma régua fina não é moldura, e só conta a que **cerca texto
    da própria região** (o ícone de navegação de um slide do Beamer, de 5 x 4 pt, desenhado
    dentro da caixa da região, não é moldura: a primeira versão da regra o tomava); a moldura desenhada em quatro traços finos (`oxed`) continua
    entrando como traço da fórmula. Limitação: uma moldura em fonte não reconhecida como
    matemática (as Type3 em bitmap do pdfTeX) cerca texto que não é região de fórmula, e
    não é percebida.
  - **Tabela vetorial vira figura.** Uma grade de retas com texto dentro é
    recortada como figura, com o aviso "região vetorial possivelmente
    tabela" e o texto das células na região; não é reconstruída como tabela.
  - **Heurísticas de figura.** Molduras, ícones, nós e caixas de texto são
    decididos por geometria (área, forma fechada, texto dentro): uma figura
    pequena dentro de uma caixa grande pode ser tomada por enfeite dela (o
    texto fica, a figura não sai); a caixa em volta de uma fórmula numa fonte
    que não é reconhecida como matemática (as Type3 em bitmap do pdfTeX) não
    vai para o Word.
  - **Apagar a linha vizinha é conservador.** Se um desenho grande da figura
    cruza o pedaço da linha de fora, nada é apagado (o branco cortaria o
    traço), e o pedaço aparece na imagem.
  - **Posição da figura sem rótulo** é a da primeira linha abaixo dela, na
    ordem nativa: em duas colunas, pode cair na coluna errada.
  - **Tamanho.** O Word com os recortes é maior: no roteiro LaTeX de
    validação, 3,5 vezes o Word só com texto (564 KB); em listas que são só
    fórmula, até 8,7 vezes (380 a 410 KB).
  - **Alternativa além de `e)`** não é marcador (ver os padrões), e numa
    fileira em destaque vai para dentro do recorte.
- **Fórmula em fonte comum**: o LibreOffice grava a equação de um `.docx` em
  Times New Roman — "x²" sai "x 2" e "½" sai "1 2", sem aviso. A detecção é
  pelo nome da fonte e pelo alfabeto matemático do Unicode; fora disso, a
  fórmula passa por texto comum.
- **Formatação** que no PDF é desenho, não fonte, não é lida: **tachado** (um
  traço por cima do texto) e sublinhado. **Sobrescrito e subscrito são lidos pela geometria**
  (um trecho menor, com a linha de base deslocada: seção "Sobrescrito e subscrito, pela
  geometria", `extraction/pdf_scripts.py`), sempre com aviso; só
  escapam os que não têm tamanho menor ou deslocamento (o "2" de "H2O" na mesma linha e no
  mesmo tamanho chega na linha). Negrito e itálico só pelo nome da fonte: um negrito
  "falso" (fonte regular desenhada mais grossa) não aparece, nem um itálico
  cujo nome diz "Oblique" em vez de "Italic".
- **Alternativas lado a lado** na mesma linha ("a) 56 b) 54 c) 8", ou depois do enunciado) **são
  divididas** em PDF e DOCX quando formam a sequência a), b), c)... (uma fileira que começa em "a)"
  precisa de pelo menos três rótulos; `parsing/inline_alternatives.py`),
  com aviso; um "a)" no meio de prosa ("resolva o item a) do problema") não é dividido. O TXT não
  passa por essa divisão: só reconhece o rótulo no começo da linha. Antes disso, só a primeira era
  reconhecida (até 155 rótulos assim num documento próprio de validação, quase todos em gabaritos).
- **Gabarito no fim** no formato "1. B": vira exercício novo, sinalizado
  (identificador duplicado, numeração que regride) — o mesmo de TXT e DOCX.
- **Seções "Soluções"** que repetem a lista inteira com as respostas dobram
  a contagem de exercícios, cada par com "identificador duplicado".
- **Cabeçalho de continuação** "Exercício N. (fonte) I", "II"... no alto de
  cada página em que a questão continua (apostilas LaTeX): cada um é um
  marcador, e a questão vira dois ou mais exercícios de mesmo número, cada um
  com as alternativas daquela página.
- **Numeração hierárquica** ("1.1", "1.2"... "9.4", capítulo.item) é reconhecida **em sequência
  de 4 itens ou mais** (Matemática Básica passou de 1/0/0 para 49/49/9); uma
  decimal solta no começo da linha ("3.14") não abre exercício, e uma sequência curta (de 2 ou
  3 itens) continua como preâmbulo (`tests/unit/test_pdf_known_limitations.py`).
- **Hifenização** de fim de linha não é desfeita: "exer-" + "cício" fica
  "exer- cício" (desfazer exigiria decidir se o hífen é da palavra).
- **Elementos de página**: a faixa de margem é fixa (12%/15%); só a linha
  feita só de dígitos tem o tipo "número de página" — um contador como
  "3 / 52" sai como cabeçalho/rodapé. Um cabeçalho que é ao mesmo tempo um
  marcador de exercício nunca sai.
- **Escaneado**: sem OCR, um PDF só de imagem é recusado; num PDF com texto,
  uma página escaneada vira só uma imagem (sinalizada), sem texto.
- **Transparência aplicada na hora de desenhar** (máscara suave no estado
  gráfico do PDF, e não na imagem) não é reproduzida: a imagem sai como o
  arquivo dela. Num PDF real, as texturas de fundo dos quadros de questão
  saem como caixas cinza de moldura escura, que na página aparecem claras.
- **Compressão com perda, só na foto grande**: a imagem convertida vai como PNG
  (sem perda), a menos que o PNG passe de **2 MiB** e a imagem não tenha
  transparência — aí vai como **JPEG de qualidade 95**. É o único caso em que a
  leitura de PDF recomprime com perda. Num PDF real, as duas capas CMYK de
  3493×4736 px viravam ~27 MiB de PNG cada, e o `.docx` tinha 70,7 MiB; com o
  JPEG, as capas ficam com 6,0 e 5,0 MiB e o `.docx` com 27,5 MiB (4 das 28
  imagens convertidas passaram do limite; os 28 JPEG originais somavam 26
  MiB).

## Geração de um DOCX novo

`output/docx_writer.write_docx(document, caminho, layout)` escreve um
Word novo a partir de um `ExerciseDocument` — é a outra metade do
objetivo do projeto: depois de **extrair** a estrutura, **reorganizá-la**.
A função recebe o documento inteiro (e não uma lista de exercícios)
porque as imagens são do documento: cada `ImageBlock` aponta para uma
chave de `ExerciseDocument.images`, e sem a coleção não haveria bytes a
reinjetar.

O que é decidido **na geração**, e não no domínio:

- **Numeração.** Os exercícios saem numerados de 1 em diante, na ordem
  em que estão. O `identifier` original (`"3"`, `"7"`, `"12"`) **não é
  alterado**: continua no domínio e no JSON, que é o que preserva a
  rastreabilidade até a origem.
- **Rótulo das alternativas.** Saem sempre no mesmo estilo, `a)`
  minúsculo, qualquer que fosse o da origem (`A)`, `(A)`, `a)`), mas a
  **letra é a da origem** (`output_label`): rotular de novo por posição mudaria o
  sentido da questão (`B`, `C`, `D` sairiam `a)`, `b)`, `c)`). Se a origem pulava
  uma letra (`A`, `B`, `D`) ou não começava em `A`, a saída mantém o que
  era e o `issues` do exercício diz "rótulos de alternativa não consecutivos",
  em vez de renumerar em silêncio. Só **sem** rótulo de origem a posição decide
  (`alternative_label`): `a)`, `b)`, …, e depois de `z)` as colunas de uma
  planilha — `aa)`, `ab)`, …, `az)`, `ba)` — em vez de derrubar a
  exportação (um falso exercício com mais de 26 itens de lista, num PDF real
  de validação, caía na 27ª alternativa).
- **Colunas.** `ExamLayout(columns=1|2)` — uma decisão de formato de
  saída, e por isso fica nesta camada, não em `domain/`. O
  `python-docx` não expõe colunas, então o `w:cols` do `w:sectPr` é
  ajustado direto no XML (`w:num`, e `w:space="708"` entre as duas
  colunas). Outro número de colunas é erro, não é ajustado em silêncio.
- **Recortes de região** (só PDF; ver "Recortes de região"). A extração
  recorta; a saída decide como exibir, com `ExamLayout(math=..., figures=...)`.
  `math`: `auto` (padrão) — fórmula em destaque como imagem, inline como
  texto; `text` — tudo como texto (o texto extraído da região no lugar do
  recorte, como antes dos recortes); `images` — toda fórmula como imagem, a
  inline pela linha inteira, uma vez, no lugar dos trechos dela.
  `figures` falso escreve o texto dos rótulos no lugar de cada figura. A
  imagem vai no tamanho em que estava na página (1 pt = 1 pt), encolhida
  só se passar da largura útil da coluna, e com **texto alternativo** igual
  ao texto da região (`wp:docPr/@descr`). Num documento sem regiões (TXT,
  DOCX), as opções não mudam nada: o `document.xml` sai idêntico.

- **Destaque do marcador e do rótulo.** Os dois saem em **negrito**.
  Eles não são conteúdo — o parser os consome ao identificar o exercício,
  e o documento gerado escreve os seus próprios —, então não há formatação
  de origem a reaplicar: o negrito faz parte do estilo de saída, como o
  `a)` minúsculo. Sem ele o rótulo se confundia com o texto da
  alternativa.

O **conteúdo** não é padronizado: negrito, itálico, tachado, sobrescrito e
subscrito de cada bloco
são preservados (perdê-los seria regressão, não normalização), a equação
volta como o mesmo OMML — o caminho já provado na extração, em que o XML
do nó é completo e pode ser reinjetado tal e qual — e a imagem volta com
os **mesmos bytes**. Uma figura usada em três alternativas continua sendo
**um** arquivo dentro do `.docx` gerado: o `python-docx` reaproveita a
parte para bytes iguais, a mesma invariante da extração vista do outro
lado.

**Tamanho da imagem.** O tamanho de exibição (`wp:extent`) é reaplicado
**desde que caiba**. Ele foi medido no documento de **origem**, cuja
largura não tem relação com a do documento de saída: numa prova real,
três figuras de 3,7 a 4,1 polegadas cabiam na área útil de 6,0 pol de uma
página em 1 coluna e **transbordavam** a coluna de 2,75 pol de um layout
de 2 colunas, ficando por baixo do texto vizinho. Antes de escrever cada
figura, a geração calcula a largura útil de **uma coluna** do layout em
uso (página − margens − espaçamento entre colunas, dividido pelo número
de colunas) e, se a imagem for mais larga, encolhe **largura e altura na
mesma proporção**, para não distorcer. Uma imagem que já cabe sai
exatamente como estava: nada é ampliado. A regra vale também para 1
coluna, onde uma figura mais larga que a área útil da página estoura do
mesmo jeito. Uma imagem sem `wp:extent` entraria no tamanho nativo do
arquivo, que é medido e limitado da mesma forma.

Consequência: com uma imagem grande, a ida e volta em 2 colunas devolve
um `wp:extent` **menor** que o de entrada. É a única coisa que a geração
altera de propósito além da numeração e dos rótulos — e a alternativa
seria entregar uma prova ilegível.

**Formatação removida por item.** `write_docx(..., strip_formatting=...)`
diz, por item, que formatação **não** deve ir para o documento:

```python
write_docx(document, "prova.docx", strip_formatting={
    (0, None): {"is_bold"},                 # enunciado do 1º exercício, sem negrito
    (2, 1):    {"is_italic", "is_strikethrough"},  # alternativa b) do 3º
    (4, None): {"is_superscript"},          # o "Ca²⁺" do 5º volta a "Ca2+"; o "H₂O" fica
})
```

- As chaves são **posições** a partir de 0 — `(exercício, None)` para o
  enunciado e `(exercício, alternativa)` para cada alternativa — e não o
  `identifier` e o `label`: identificador repetido no documento e rótulo
  repetido no exercício são justamente casos que o parser sinaliza, e
  tornariam a chave ambígua.
- Os nomes (`FORMATTING_FIELDS`) são `is_bold`, `is_italic` e
  `is_strikethrough` — os campos booleanos do `TextBlock`, o mesmo
  vocabulário do domínio e do JSON — e `is_superscript` e `is_subscript`,
  um para cada valor de `vertical_align` que não é "na linha". Esses dois
  **não** espelham o domínio, de propósito: no bloco é um campo só, porque
  um trecho não é as duas coisas; no pedido de remoção são dois, porque um
  item pode ter as duas em trechos diferentes e o usuário pode querer tirar
  só uma. Tirar o sobrescrito de um trecho o devolve à linha, e não o
  transforma em subscrito.
- Só remove: pedir para tirar o que o item não tem é inócuo, e nada é
  acrescentado. O número do exercício e o rótulo da alternativa ficam em
  negrito; equações e imagens não mudam. A distinção entre troca de
  parágrafo e quebra manual é feita com o bloco **original**, então tirar
  o negrito (ou o sobrescrito) de um `"\n"` que veio de um run não o
  transforma em parágrafo.
- Sem o parâmetro (ou com `{}`), o documento sai idêntico ao de antes. Um
  pedido impossível — exercício ou alternativa que não existe, formatação
  desconhecida — é `ValueError`, e nenhum arquivo é gravado.

Quem usa: só a interface gráfica. A CLI não tem opção para isso e exporta
sempre com toda a formatação.

**Prova montada com vários documentos.** `write_exam(itens, caminho,
layout, preambles=..., strip_formatting=...)` escreve uma prova com
exercícios de um ou mais documentos; `write_docx(documento)` é o caso
particular de um documento só (todos os exercícios, na ordem, abertos pelo
preâmbulo dele) e produz exatamente o arquivo de antes.

- `itens` é uma lista de `ExamItem(source, exercise)` **na ordem final**.
  Cada exercício carrega o documento de onde veio, e é nele que as suas
  imagens são buscadas: a chave de um `ImageBlock`
  (`word/media/image1.png`) só tem sentido dentro do documento dela, e dois
  documentos quase sempre usam a mesma chave para figuras diferentes. Nada
  colide — nem imagem, nem numeração, nem formatação.
- A numeração sai da **posição na lista final**, nunca do `identifier`: dois
  "Exercício 1" de arquivos diferentes são, por exemplo, o 3 e o 7 da prova
  montada. Os rótulos das alternativas são os da origem (ver acima).
- `preambles` são os documentos cujo preâmbulo abre a prova, nesta ordem;
  um documento sem preâmbulo é pulado. A escolha de quais entram é de quem
  chama — na interface gráfica, o "Incluir" de cada preâmbulo.
- As chaves de `strip_formatting` seguem o mesmo padrão de posição, agora
  a posição **na lista final**.
- Duas figuras com **os mesmos bytes** vindas de documentos diferentes
  viram um arquivo só dentro do `.docx`: é o `python-docx` que reaproveita a
  parte por conteúdo, como já fazia dentro de um documento. Não há
  deduplicação por chave nem nenhuma outra comparação entre documentos.

**Quebra de linha.** O modelo distingue duas coisas que o Word também
distingue, e a geração não as troca: um bloco que é só `"\n"` sem
formatação é o vão **entre dois parágrafos** e vira parágrafo novo; um
`"\n"` **dentro** do texto de um bloco é uma quebra manual (Shift+Enter)
e vira `w:br`. O caso apareceu numa lista real, no cabeçalho de
identificação do aluno (`Aluno(a): ___ ⏎ Turma: ___`): transformá-lo em
três parágrafos mudaria o espaçamento da prova.

Casos sem conteúdo a reinjetar:

- um `ImageBlock` **sem bytes** (o `w:drawing` era um gráfico, uma forma
  ou uma imagem vinculada) marca o lugar com o texto
  `[imagem não disponível]`, em vez de a posição sumir do documento sem
  ninguém notar;
- um `ImageBlock` que aponta para uma chave **ausente** de `images` é
  erro (`ValueError`): o documento está inconsistente e a figura seria
  perdida;
- um tipo de bloco sem escrita definida levanta `TypeError`, a mesma
  regra do exportador JSON.

**Ida e volta.** `tests/integration/test_output_docx.py` gera o `.docx` e
o reextrai com o extrator de sempre: bloco a bloco, o que volta é igual
ao que entrou (texto com formatação, XML canônico da equação, bytes e
tamanho da imagem). É o equivalente, para a saída, das invariantes de
"nada se perde, nada é reescrito" — e a prova de que o arquivo gerado é
um Word de verdade, não bytes que abrem por acaso. Gerar de novo a partir
do documento já gerado não muda mais nada.

Quem chama: a CLI (`--output-docx`, com `--columns`, sempre um documento),
a interface gráfica (**Exportar Word…**, com o controle de colunas, a
prova montada) e quem usa a biblioteca. Nenhuma das duas interfaces decide
nada sobre o documento gerado: as duas passam pelo mesmo gerador com um
`ExamLayout`, e um teste confere que, com um arquivo só, o que a GUI grava
é o mesmo que a CLI grava.

Fora desta etapa, por decisão, não por esquecimento: cabeçalho, rodapé,
número de página, outros estilos de rótulo além do padrão, embaralhamento
de exercícios ou de alternativas, gabarito e deduplicação de imagem entre
documentos. (A exportação em PDF existe — ver adiante —, como conversão do
Word; a leitura de PDF também, como formato de entrada — ver "Leitura de
PDF".) A CLI continua com um documento
por vez.

**Observação para trabalho futuro (não é tarefa).** Em 2 colunas, um
enunciado que começa perto do fim de uma coluna pode ser cortado no meio e
continuar no alto da coluna seguinte. Uma solução possível seria uma quebra
controlada antes do exercício que não coubesse inteiro no espaço que resta
— por exemplo, "manter com o próximo" (`w:keepNext`) nos parágrafos de um
mesmo exercício, ou uma quebra de coluna explícita. Não foi implementado:
fica registrado aqui para a ideia não se perder.

## Exportação em PDF

O PDF **não é um segundo gerador**: é o `.docx` que `write_docx`/`write_exam`
já produzem (numeração, rótulos, colunas, equações, imagens, sobrescrito e
subscrito), convertido por `soffice --headless --convert-to pdf`
(`output/pdf_writer.py`). Reimplementar o layout inteiro num gerador próprio
seria refazer o que o Word e o LibreOffice já fazem. Como o layout é o do
LibreOffice, e não o do Word, a paginação pode diferir em detalhes; na lista
FUVEST as páginas batem (9 em 1 coluna e 7 em 2), e as fontes não instaladas
são trocadas por equivalentes de mesma métrica (Caladea no lugar da Cambria).

**Onde está o conversor** (`find_soffice`, uma função só, dois contextos):

1. **Programa empacotado, pasta (onedir).** A cópia do LibreOffice vem em
   `libreoffice\` ao lado do `Provarq.exe` e é procurada **só ali**,
   relativa à pasta do próprio executável (e não ao diretório de trabalho).
   Sem a pasta, o recurso está **indisponível**: não se cai para o `PATH`, para
   não usar por engano uma instalação do sistema de outra versão que a testada.
   É o caso do arquivo único (onefile), que não a inclui.
2. **CLI e desenvolvimento** (código-fonte, sem a pasta): o `soffice.exe` do
   `PATH` ou das pastas de instalação padrão. É conveniência de quem
   desenvolve, não o caminho que chega à mão do usuário.

**A conversão**: gera o `.docx` numa pasta temporária, converte com um **perfil
do LibreOffice isolado e novo a cada chamada** (`-env:UserInstallation`, sem
tocar no perfil do usuário nem depender dele), sem console
(`CREATE_NO_WINDOW`, para uma janela gráfica não abrir um terminal) e com
**tempo limite** (2 minutos). O PDF só chega ao destino inteiro (copiado ao lado
e trocado), e um erro nunca deixa um arquivo parcial. **Não sobra processo**: o
`soffice.exe` é só o lançador do `soffice.bin`, e um tempo limite que matasse só
o primeiro deixaria o segundo vivo — a árvore inteira é encerrada, também numa
interrupção. `PdfExportUnavailable` (sem conversor) é um `ImportError`, como o
`python-docx` ausente, e `PdfExportError` (a conversão falhou) é um `OSError`:
a CLI e a GUI os traduzem pelas mesmas funções de `pipeline/messages.py`.

**Custo medido (Windows, LibreOffice 26.8.0.3 reduzido)**: cerca de 4 s por PDF
dentro do pacote nesta máquina, mais lenta que de costume (~2 s com ela
livre). O perfil novo a cada chamada é a maior parte disso: um perfil fixo
reduziria cada conversão a ~1 s, ao custo de depender de um estado em disco.

## Modelos de prova

O professor fornece um `.docx` (ou `.dotx`) de **modelo de prova** — cabeçalho, rodapé, margens,
bordas de página, estilos — e a saída Word (e, a partir dela, o PDF) é **esse documento duplicado**,
com as questões inseridas. O modelo é a **base**: o programa o abre com o `python-docx` e mantém
intactas todas as partes que não precisam mudar (cabeçalhos e rodapés, inclusive de primeira
página e de páginas pares; estilos; numeração; tema; configurações; propriedades de seção, com
margens, colunas e bordas de página; as imagens do cabeçalho; os campos de página e de data). Nada
é reconstruído a partir de valores inferidos, e o texto das questões não é alterado (um teste
compara o texto antes e depois). Esta seção descreve o núcleo e a CLI; a janela (a aba 3, "Modelo e campos")
reutiliza o resultado estruturado (`pipeline.model.ModelPlan`, `ModelResult`) e as
mensagens prontas (`MESSAGE_NEEDS_EXPLICIT_MARKER`, `MESSAGE_NEEDS_USER_MARK`).

```bash
python -m exercise_formatter prova.docx --model modelo.docx --output-docx saida.docx \
    --field docente="Ana Paula" --field disciplina=Geografia --field data=auto
python -m exercise_formatter prova.txt --model modelo.docx --output-pdf saida.pdf --columns 2
python -m exercise_formatter --inspect-model modelo.docx        # só leitura
python -m exercise_formatter --list-model-blocks modelo.docx    # só leitura
```

### Onde as questões entram: quatro estados

| Estado | Quando | O que acontece |
| --- | --- | --- |
| `explicit_marker` | um parágrafo com **só** `{{QUESTOES}}` (também `{{QUESTÕES}}` e `{{EXERCICIOS}}`, sem diferenciar maiúsculas nem acento), no corpo ou numa célula de tabela | **sempre vence** (é a instrução explícita do professor): o parágrafo do marcador sai e as questões entram nele; questões de exemplo que existam ficam; um segundo marcador é removido com aviso |
| `auto_detected` | sem marcador, as questões de exemplo do modelo (achadas pelo extrator e pelo parser de DOCX) formam uma **faixa contínua**, em nível superior do corpo e com limites claros | a faixa é trocada pelas questões; os blocos removidos (resumo de 60 caracteres cada) saem no resultado e geram aviso; tudo antes e depois fica. Um modelo de **corpo vazio** recebe as questões no fim (`append`), com aviso |
| `needs_user_mark` | nenhuma faixa, ou ambígua: grupos descontínuos, título ou texto entre as questões, tabela no meio, questões em tabela, limite incerto | **nada é modificado**; o resultado traz os blocos candidatos (caminho, tipo, estilo, trecho) e a CLI sai com o código **3** |
| `needs_explicit_marker` | a posição não é identificável: questões em caixa de texto ou forma, controle de conteúdo, ou corpo sem parágrafos nem tabelas | **nada é modificado**; a mensagem pronta (constante) pede o marcador `{{QUESTOES}}`; a CLI sai com o código **3** |

A faixa automática exige: só parágrafos entre a primeira e a última questão, sem título (`Heading`,
`Título`) no meio, só parágrafos **vazios** entre uma questão e a seguinte, e um limite claro depois
da última (fim do corpo, uma tabela, um parágrafo vazio, uma quebra de seção ou um parágrafo de
**outro estilo**: o texto seguinte no mesmo estilo pode ser a continuação da última alternativa).

**Marcação do professor** (para `needs_user_mark`): o caminho de um bloco do corpo (`12`) ou de um
parágrafo de célula (`tabela/linha/coluna/parágrafo`, por exemplo `3/0/1/0`; os índices contam a
partir de 0, e `--list-model-blocks` mostra todos), o modo `before` (padrão), `after` ou `replace`
e, só em `replace` e em nível superior, um bloco final (`--replace-through`) para trocar uma faixa
de exemplos. O caminho é validado (erro em português se não existe). Uma marcação vale também
sobre o modo automático (é explícita), mas **nunca** sobre o marcador, nem em
`needs_explicit_marker`. Um parágrafo da faixa trocada que guarda uma quebra de seção do modelo é
esvaziado, não removido (a quebra é mantida, com aviso).

### Campos no modelo

`{docente}`, `{disciplina}`, `{serie}`, `{turma}`, `{estudante}`, `{cidade}` e `{data}` no corpo e em
**todos** os cabeçalhos e rodapés (padrão, primeira página, páginas pares; também em caixas de
texto), mesmo divididos em vários trechos de texto: o valor entra no primeiro trecho, com a
formatação dele. Os valores vêm de `--field nome=valor` (repetível; sem diferenciar maiúsculas
nem acento; um nome desconhecido é erro); `{data}` aceita `auto` (a data de hoje, dd/mm/aaaa). Um
campo sem valor fica vazio e é listado no aviso "campos sem valor". O texto que não é campo
("Estudante: ______") não é tocado.

### Estilo das questões

Por prioridade, para o enunciado e as alternativas **separadamente**: (1) o estilo de parágrafo
**nomeado** do modelo (`Questão`, `Questao`, `Enunciado`, `Exercício` para o enunciado;
`Alternativa` para as alternativas; sem diferenciar maiúsculas, acento nem plural); (2) o formato
das **questões de exemplo** do modelo (a formatação do parágrafo — espaçamento, recuos —, a fonte e
o tamanho do texto e se o número ou o rótulo está em negrito), aplicado como formatação direta;
(3) o estilo Normal do modelo com os padrões do gerador. A saída informa qual foi usado. A
numeração das questões e o rótulo das alternativas continuam sendo texto, como sempre; imagens,
equações recortadas e sobrescritos e subscritos não mudam.

**Cabeçalho da questão.** Muitos modelos abrem cada questão de exemplo com um parágrafo de **cabeçalho** (o
número, a pontuação e a habilidade da BNCC: "Questão 01 (2 pts)  H: EF06CI14", com bordas em cima e embaixo e
fonte menor), e o **enunciado** vem no parágrafo de baixo, com outro formato (às vezes vazio, só sombreado), seguido
de parágrafos vazios de linhas de resposta. Quando o exemplo tem essa forma (o parágrafo do marcador é só marcador,
parênteses e códigos — sem pergunta —, há ao menos duas questões de exemplo e, entre o cabeçalho e a próxima, um
parágrafo que não é alternativa), cada questão sai com os papéis separados: (a) o **cabeçalho**, com a formatação do
parágrafo e do texto do exemplo, o número da questão (com o mesmo zero à esquerda), os parênteses **vazios** para o
professor preencher e os códigos depois de um rótulo ("H:") em branco — nada do texto do exemplo vai para a saída; (b)
o **enunciado**, sem o número, no formato do enunciado do exemplo; (c) as **alternativas**, no formato de alternativa.
As **linhas de resposta** do exemplo não são geradas (limitação: o aviso diz quantas eram). Se a estrutura é
ambígua (uma questão de exemplo só, nada entre o cabeçalho e a próxima, tabela no meio, alternativa logo abaixo),
vale o comportamento de antes (o número no enunciado, com o formato do parágrafo do marcador) e a saída avisa. Na
janela, o campo **Habilidade (BNCC)** do painel de partes escreve o código no espaço do cabeçalho (o rótulo "H:", ou o
último parêntese); em branco por padrão, e sem efeito num modelo sem cabeçalho. Os **parágrafos vazios do fim do
corpo** do modelo (invisíveis) saem, para as questões não deixarem uma página em branco no fim; a saída avisa quantos.

### Colunas

Por padrão valem as do modelo. `--columns 1|2` vale **só para a faixa das questões**, com quebras de
seção contínuas: a faixa vira uma seção com cópia das propriedades do modelo (margens, bordas de
página, referências de cabeçalho e rodapé), o que vem antes mantém as propriedades originais, e a
seção original, que passa a começar continuamente, segue depois. Dentro de uma célula de tabela o
pedido é ignorado, com aviso.

### Como criar um modelo

No Word, monte a prova como sempre (cabeçalho, rodapé, bordas), escreva `{{QUESTOES}}` sozinho em um
parágrafo onde as questões devem entrar e, se quiser, os campos `{docente}`, `{turma}`… no cabeçalho
ou no corpo; crie os estilos `Questão` e `Alternativa` para controlar o formato. Sem o marcador, o
programa tenta usar as questões de exemplo do modelo. Salve como `.docx` ou `.dotx`.

### Formatos, fontes e avisos

`.docx` e `.dotx` são aceitos (a saída é sempre `.docx`). `.doc`, `.docm` (as macros **não são
preservadas**), arquivo protegido por senha ou corrompido dão erro em português. As fontes usadas
no modelo (estilos, tema, trechos, cabeçalhos e rodapés) são lidas, e uma sem equivalente livre
entre as do LibreOffice embutido gera aviso, que vale para o **PDF** (o Word mantém o nome
original): Calibri → Carlito, Cambria → Caladea, Arial → Liberation Sans, Times New Roman →
Liberation Serif, Courier New → Liberation Mono (e Arial Narrow, Helvetica, Times, Courier,
Symbol, Cambria Math, além das próprias fontes livres embutidas).

### O que a CLI diz e o código de saída

`--inspect-model` imprime o estado e o modo de inserção, os blocos que o modo automático removeria,
os campos por parte do documento, o estilo das questões, as fontes e a equivalência, as colunas, as
bordas de página, o cabeçalho diferente na primeira página e nas páginas pares, os avisos e os erros.
Com `--model`, a CLI confere o lugar **antes de gravar qualquer arquivo**; em `needs_user_mark` ou
`needs_explicit_marker` sem marcação válida, imprime a mensagem e como agir e sai com o código **3**
(`1` é erro, `2` é uso inválido), sem gravar nada, nem o JSON de `-o`.

### Limitações

- O extrator lê só os parágrafos de **nível superior** do corpo: questões de exemplo dentro de
  tabela, caixa de texto ou controle de conteúdo não são trocadas automaticamente (o professor
  marca, ou usa o marcador). A numeração automática do Word nos exemplos do modelo não é lida (o leitor do modelo não reconstrói o número).
- Numa **tabela**, caixa de texto ou controle de conteúdo, só conta como questão um parágrafo
  "Questão N" ou "Exercício N", ou um marcador numérico ("1.", "2)", "3 -") **com alternativas**
  ("a) ...") no mesmo contêiner: uma lista numerada de instruções num cabeçalho em tabela ("1- Leia
  com atenção") não é questão. Foi o que o modelo real de validação mostrou: a primeira versão da
  regra tomava essa lista por questões e pedia a marcação à toa.
- Um modelo sem o marcador, com texto depois da última questão **no mesmo estilo** dela, é
  ambíguo e pede a marcação.
- O preâmbulo do documento de origem (o texto introdutório, antes da primeira questão) **não** entra
  na saída com modelo, que tem o dele; `--preamble` (CLI) ou a caixa "Incluir o texto introdutório do
  documento original" (GUI) o incluem, antes das questões. O JSON o traz sempre. Sem modelo, o
  preâmbulo abre o documento, como sempre.
- Com `--columns`, a imagem de uma questão é limitada à largura da coluna do modelo (ou da
  faixa) e da célula; colunas de larguras desiguais no modelo são tratadas como iguais.
- `--model` vale para a saída Word e PDF; o JSON não muda.
- As macros de um `.dotx` com projeto VBA não são preservadas (aviso); `.docm` é recusado.

## Leitura do arquivo

`extract_txt` lê em `utf-8-sig`: um BOM no início do arquivo (comum em
editores do Windows) impediria o primeiro marcador de casar com o
início da linha e faria o documento inteiro ser perdido. Arquivos
CRLF também são aceitos — o modo texto do Python normaliza as quebras
de linha, e os offsets de `SourcePosition` são relativos a esse texto
normalizado, não à contagem de bytes do arquivo original.

## Intérprete de pedidos e o árbitro de blocos (avaliado e não integrado)

**O programa distribuído não usa nenhum modelo de linguagem:** a janela e a linha de comando não o chamam, e o pacote não traz modelo nem servidor. O código-fonte mantém, como biblioteca ainda não ligada à interface, um intérprete de pedidos e o motor de inferência local. O árbitro de blocos foi retirado e ficou só como experimento reproduzível em `experiments/arbitro_llm/`. Não há opção nem configuração para ligar um modelo, e o executável não inclui essas bibliotecas.

- **Intérprete de pedidos** (`pipeline/interprete.py`): um registro fechado de funções da janela, um validador estrito (função desconhecida, parâmetro faltando ou do tipo errado vira `nao_entendi` e não executa
  nada) e a execução só com a confirmação do usuário (a função e os parâmetros em português) e registrada no log. Existe como biblioteca; ainda não está ligado à janela nem à linha de comando.
- **Motor** (`pipeline/llm.py`): `LLMBackend` (saída presa por gramática ou esquema, temperatura 0, tempo limite), `FakeBackend`, `LlamaCppBackend` e `LlamaServerBackend` (o `llama-server` como processo filho em 127.0.0.1, que sobe só na primeira consulta e
  encerra só o filho que iniciou), todos com falha segura, e o `LLMInterpreter` sobre eles.
- **Árbitro de blocos: avaliado e retirado do produto.** Era um modelo que escolhia só o rótulo de um conjunto fechado, para blocos de confiança média e baixa do PDF, sem nunca passar texto de volta ao leitor. Nos 199 casos reais rotulados
  ele acertou 71% contra 94% do parser (corrige 4 e estraga 49), e o critério de aceite nos conjuntos sintéticos não fechou. Por isso **não há opção de linha de comando, caixa na janela, gancho no leitor nem
  empacotamento dele**. O código que reproduz as medições (o árbitro, os pedidos, o prompt, a leitura com as decisões reaplicadas e os testes) está em `experiments/arbitro_llm/`; os números, em
  `experiments/medicao/llm_reais_estatisticas.md`, `llm_medicao.md` e `llm_reais.md`.

## Limitações conhecidas

Registradas aqui, e fixadas em `tests/unit/test_known_limitations.py`,
para que qualquer mudança nesse comportamento apareça como falha de
teste (as do PDF estão em "Leitura de PDF", acima):

- **Marcadores falsos por início de linha.** A detecção não é
  semântica: uma linha que comece com `1. ` é sempre tratada como
  marcador. Uma lista numerada dentro do enunciado (`1.`, `2.`, `3.`)
  é segmentada como se fossem exercícios novos. O parser não tenta
  remontar o enunciado original — isso seria adivinhar. Ele sinaliza o
  ponto em que a numeração reinicia (`low`); os itens seguintes da
  lista, que continuam a contagem, permanecem indistinguíveis de
  questões reais.
- **Alternativas além de `E`.** Uma sexta alternativa (`f)`) não é
  reconhecida como rótulo e permanece dentro do texto da alternativa
  `e)`. O conteúdo é preservado; a estrutura não o separa.
- **JPEG que o Word não aceita num DOCX de entrada.** Um `.docx` com uma
  imagem JPEG com o marcador da Adobe (ou CMYK) é lido normalmente, mas a
  geração do Word cai (`UnrecognizedImageError` do `python-docx`): a
  conversão para PNG existe só na leitura de PDF. Fixado em
  `tests/unit/test_docx_images.py`.
- **Questão sem nenhuma alternativa.** É classificada como `open`, sem
  sinalização: uma questão de múltipla escolha que perdeu todas as
  alternativas é indistinguível de uma questão discursiva sem olhar o
  resto do documento.

## O que esta versão **não** faz (por decisão de escopo)

IA (o programa distribuído não usa modelo de linguagem: a janela e a linha de comando não o chamam, e o pacote não traz modelo nem servidor; o código-fonte mantém bibliotecas ainda não ligadas à interface, ver "Intérprete de pedidos e o árbitro de blocos"),
API externa, OCR, geração de LaTeX, correção gramatical, formatação ABNT. A interface gráfica é uma primeira versão:
não renderiza equações, e lê o arquivo e gera os formatos **em segundo plano**
(`BackgroundRunner`, com barra de progresso: a janela continua respondendo, e os comandos que
mexeriam na sessão ficam bloqueados enquanto a tarefa roda, `_idle_only`).

## Pontos de extensão futura (ainda não implementados em código)

Para manter a arquitetura simples nesta etapa, os contratos abaixo
são apenas convenções documentadas — não existem classes abstratas
no código ainda. Devem ser formalizados (ex.: com uma classe base ou
`Protocol`) quando houver uma segunda implementação real de cada um:

- **Novos extratores** (`ocr_extractor.py`): a convenção original era
  `extract_<formato>(path) -> RawDocument`, igual a `extract_txt`. Os
  extratores DOCX e PDF não a seguem (são classes e devolvem
  `RichRawDocument`), e o pipeline tem uma função por formato (`run`,
  `run_docx` e `run_pdf`) mais o despachante `run_file`, que escolhe pela
  extensão. Com o terceiro formato, os dois extratores ricos têm o mesmo
  formato (classe com `extract()`, mesma ponte de parsing): é o momento de
  decidir se isso vira contrato; o despachante continua um `if` por
  extensão. A ponte de parsing comum ainda se chama `docx_parser.py` — o
  nome é da origem, não do que ela faz.
- **Novos tipos de exercício** (verdadeiro/falso, associação de
  colunas, lacunas): `ExerciseType` é um `Enum`, pronto para receber
  novos valores.
- **Geradores de saída** (LaTeX, templates de prova): devem
  receber os exercícios escolhidos — cada um com o seu documento de
  origem, como o `ExamItem` — e produzir o formato desejado, sem
  depender de como o documento foi originalmente extraído. O primeiro
  deles já existe (`output/docx_writer.py`) e segue essa convenção; um
  segundo é que diria se há contrato a formalizar — e se `ExamLayout`
  serve a mais de um formato ou se cada um tem a sua configuração.
- **Configuração de padrões**: os regex de `exercise_formatter/patterns.py`
  podem futuramente migrar para um arquivo de configuração
  (YAML/JSON) editável pelo usuário, sem alterar a lógica de
  segmentação/parsing.

Trabalho futuro dos recortes de região, nesta ordem (nada disso existe em
código; o ponto de extensão é `Region.latex`, ver "Recortes de região"):

1. **Equações editáveis**: reconhecer o recorte (OCR de fórmula → LaTeX) e
   escrever a equação do Word (OMML) no lugar da imagem.
2. **Entrada `.tex`**: ler o código-fonte LaTeX, que já tem as fórmulas e
   as figuras como estrutura.
3. **Editor de equações**: corrigir na interface a fórmula reconhecida.
4. **Classificador**: decidir fórmula, figura e texto com um modelo (LLM ou
   treinado), em vez das heurísticas de geometria.
