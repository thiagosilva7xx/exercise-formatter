# Empacotamento

O onedir **não exige Python, Office, LibreOffice nem VC++ Redistributable**: o passo de build copia o runtime do Visual C++
(`msvcp140*`, `vcruntime140*`, `concrt140`...) de `libreoffice\System64\` para `libreoffice\program\`, ao lado do `soffice.exe`.

Os builds do Provarq e a cópia do LibreOffice que vai dentro do
pacote em pasta. O README da raiz (seção "Empacotamento") explica o que cada
pacote é; aqui está **como refazê-los** — em especial, como atualizar o
LibreOffice quando uma versão nova sair.

```bash
pip install -e ".[docx,gui,pdfcheck]" pyinstaller     # uma vez

python packaging/build.py libreoffice   # a cópia reduzida (lento; uma vez por versão)
python packaging/build.py onedir        # pasta, COM o LibreOffice e a exportação em PDF
python packaging/build.py onefile       # arquivo único, SEM o LibreOffice (não suportado nesta versão)
```

**O onefile não é suportado nesta versão**: a entrega e o teste físico (`docs/teste-fisico.md`) são só do onedir.
O script e o `.spec` ficam no repositório, mas esse build não é construído nem testado no fluxo de entrega.

## Por que só o onedir tem PDF

O PDF é o Word do gerador convertido pelo `soffice --headless`. Sem exigir
instalação na máquina de destino, o conversor vai numa pasta `libreoffice/` ao
lado do executável (**434 MiB**, contra 48 MiB do programa).

No **arquivo único** isso não funciona: ele se descompacta em `%TEMP%` a cada
execução, e com a cópia embutida a janela leva **6,3 a 13,1 s** para abrir,
contra 0,75 a 1,1 s hoje. Está decidido e medido; `build.py onefile` não copia
nada, e há testes que garantem isso.

O programa procura o conversor **só** ao lado do próprio executável
(`libreoffice/program/soffice.exe`), nunca pelo PATH: uma instalação do sistema
pode ser de outra versão que a testada. Sem a pasta, o botão "Exportar PDF…"
fica desabilitado e diz por quê.

## O que `build.py libreoffice` faz

1. Confere o instalador oficial (MSI) contra `libreoffice.lock.json`: o SHA-256
   e a assinatura da The Document Foundation. Baixa com `--download`, ou usa o
   que estiver em `--msi`.
2. **Extrai** com `msiexec /a` — uma *instalação administrativa*, que só copia os
   arquivos para uma pasta: não toca no registro e **não exige administrador**
   (o MSI comum falha com 1603 sem elevação).
3. **Reduz**: remove os componentes que a conversão Word → PDF não usa, **um
   grupo por vez**. Depois de cada grupo, converte os documentos do projeto (as
   provas geradas a partir dos fixtures, em 1 e 2 colunas, com equação, imagem e
   sobrescrito/subscrito) com a mesma função que a exportação usa, com perfil
   novo, e compara com o PDF da pasta completa em **páginas, texto e fontes**. Se
   algo muda, ou se a conversão quebra, o grupo **volta**.
4. Compara o resultado com o lock (arquivos e bytes) e grava
   `build/libreoffice.manifest.json`.

Tudo fica em `build/` (que não é versionado). Os grupos, e o que **não** pode
sair e por quê, estão em `packaging/libreoffice.py` (`GROUPS` e `KEPT`).

Resultado para a 26.8.0.3: **1.504 → 434,4 MiB** (2.491 arquivos), o mesmo em
todas as execuções — os arquivos são idênticos aos da primeira validação.

| Grupo removido | Ganho |
|---|---|
| Dicionários e extensões | 462,3 MiB |
| Idiomas da interface | 261,5 MiB |
| Registro de idiomas | 90,1 MiB |
| Temas de ícones | 71,7 MiB |
| Python | 38,8 MiB |
| Calc (DLLs) | 34,0 MiB |
| Instalador, créditos, readmes, ajuda | 33,7 MiB |
| Galeria, modelos, assistentes, autotexto | 29,0 MiB |
| Importador de PDF | 16,9 MiB |
| Interface do Calc, Impress, Draw, Base | 14,2 MiB |
| Draw/Impress (DLLs) | 12,8 MiB |
| Java, Basic, paletas, fontes não latinas, Base (DLLs), registros | ~24 MiB |

## Atualizar o LibreOffice

1. Escolha a versão em <https://download.documentfoundation.org/libreoffice/stable/>
   e baixe o MSI de 64 bits (`Win_x86-64.msi`). Confira a versão exata (o
   `ProductVersion` do MSI, por exemplo `26.8.0.3`) e o SHA-256.
2. Atualize `libreoffice.lock.json`: `version`, `buildid` (está em
   `program/version.ini` da cópia), `msi` (arquivo, URL, SHA-256, tamanho) e
   `source` (o diretório e o tarball da **mesma** versão, em
   `.../libreoffice/src/<versão>/`). Deixe `reduced` como está por ora.
3. Atualize os avisos de terceiros — a seção do LibreOffice em
   **`src/exercise_formatter/pipeline/third_party.py`**, de onde o
   `THIRD_PARTY_NOTICES.txt` do onedir é gerado — com a versão, o commit e o
   endereço do código-fonte. Um teste (`tests/unit/test_packaging.py`) falha se o aviso não
   bater com o lock: apontar para o código-fonte de outra versão é um erro de
   licença.
4. `python packaging/build.py libreoffice --msi <o novo MSI>`. Sem `--fast`: cada
   grupo é testado sozinho, e um que passou a falhar (um DLL novo que virou
   dependência dura, por exemplo) aparece como **REVERTIDO** com o motivo, e não
   como um pacote quebrado. Confira os avisos: a ferramenta compara com o lock e
   diz se a cópia tem outro tamanho.
5. Se a ferramenta reverteu um grupo, ele entra em `KEPT` (com o motivo) — ou,
   se o problema for de outra natureza, investigue antes. Se uma versão nova
   trouxe arquivos que dá para tirar, acrescente um grupo em `GROUPS`.
6. Atualize `reduced` no lock (arquivos e bytes que a ferramenta informou), rode
   a suíte, e construa o `onedir`. Valide o PDF **de dentro do pacote**:

   ```bash
   dist/onedir/Provarq/Provarq.exe --self-test prova.docx --self-test-pdf --self-test-dir saida/
   # self-test OK: ...
   # self-test-pdf OK: conversor ...\libreoffice\program\soffice.exe, 1 coluna(s): N bytes, 2 coluna(s): M bytes
   ```

   e abra os PDFs de `saida/`. O mesmo comando no **onefile** deve responder
   `self-test-pdf INDISPONIVEL: ...` (código de saída 2): é a confirmação de que
   ele continua sem o recurso.

## Licenças

`LICENSE.html`, `license.txt` e `NOTICE` ficam **intactos** na raiz de
`libreoffice/`, como vieram; a ferramenta se recusa a removê-los, e o
`build.py onedir` se recusa a instalar uma cópia que não os tenha.
`THIRD_PARTY_NOTICES.txt` (MPL 2.0, fontes SIL OFL 1.1 e o endereço do
código-fonte da versão exata — e o aviso do PyMuPDF/MuPDF, AGPL v3) vai para a
raiz do pacote, gerado de `src/exercise_formatter/pipeline/third_party.py`,
junto com `LICENSE-AGPL-3.0.txt`; o arquivo único os imprime com `--licenses`. Nada do LibreOffice é
modificado — só arquivos são removidos —, e o nome "LibreOffice" não faz parte
do nome do produto.

## Instalador não verificado

`python packaging/build.py libreoffice` confere o MSI contra o `libreoffice.lock.json` (o SHA-256 e a assinatura
Authenticode) **antes** de qualquer `msiexec`: se algo diverge, aborta com erro e não extrai nada. Só
`--allow-unverified` deixa seguir, e o relatório leva "INSTALADOR NÃO VERIFICADO" como primeiro aviso.

## Build de lançamento (`--release`)

`python packaging/build.py onedir --release` (e `onefile --release`): se o endereço do código-fonte nos avisos de
terceiros (`third_party.PROJECT_SOURCE_URL`) ainda é um marcador (`<...>`), o build **aborta** antes de começar. Sem
`--release`, continua só um aviso.
