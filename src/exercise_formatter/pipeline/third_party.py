from dataclasses import dataclass

PROJECT_SOURCE_URL = "https://github.com/thiagosilva7xx/exercise-formatter"
PYMUPDF_VERSION = "1.28.2"
MUPDF_VERSION = "1.28.2"
SV_TTK_VERSION = "2.6.1"
LICENSE_FILE = "LICENSE-AGPL-3.0.txt"

_BASE = rf"""AVISOS DE TERCEIROS / THIRD-PARTY NOTICES
==========================================

Estes avisos acompanham o Provarq. No pacote em pasta (onedir)
estão no arquivo THIRD_PARTY_NOTICES.txt, ao lado do executável. O arquivo
único (onefile) não leva arquivo ao lado e os imprime com:
    Provarq.exe --licenses
These notices ship with Provarq: in the folder (onedir) package
as THIRD_PARTY_NOTICES.txt next to the executable; the single-file (onefile)
package prints them with the --licenses option above.


Provarq (este programa / this program)
--------------------------------------

O Provarq é software livre, distribuído sob a GNU Affero General
Public License, versão 3 ou (a seu critério) qualquer versão posterior
(AGPL-3.0-or-later). O texto da licença vai junto ({LICENSE_FILE} no pacote
em pasta; ao final de --licenses no arquivo único), e o código-fonte está em:
  {PROJECT_SOURCE_URL}

Provarq is free software, licensed under the GNU Affero General
Public License, version 3 or (at your option) any later version
(AGPL-3.0-or-later). The license text ships with it (see above), and the
source code is at the address above.


PyMuPDF / MuPDF (as duas versões / both packages)
-------------------------------------------------

A leitura de PDF usa o PyMuPDF {PYMUPDF_VERSION}, que inclui o MuPDF
{MUPDF_VERSION}, da Artifex Software, Inc. Os dois são distribuídos sob licença
dupla: GNU Affero General Public License, versão 3 (AGPL v3), ou licença
comercial da Artifex. Este programa os usa sob a AGPL v3. Ela garante a
quem recebe este programa o direito ao código-fonte correspondente completo
dele, disponível no endereço abaixo.

PDF reading uses PyMuPDF {PYMUPDF_VERSION}, which includes MuPDF {MUPDF_VERSION}, by
Artifex Software, Inc. Both are dual licensed under the GNU Affero General
Public License, version 3 (AGPL v3), or an Artifex commercial license. This
program uses them under the AGPL v3, which entitles whoever receives this
program to its complete corresponding source code, available at the
address below.

Texto da licença / License text:
  {LICENSE_FILE} (pacote em pasta / folder package), ou ao final de
  --licenses (arquivo único / single file);
  https://www.gnu.org/licenses/agpl-3.0.html

Código-fonte / Source code:
  Provarq (este programa / this program):
    {PROJECT_SOURCE_URL}
  PyMuPDF {PYMUPDF_VERSION}:
    https://github.com/pymupdf/pymupdf   (tag {PYMUPDF_VERSION})
    https://pypi.org/project/PyMuPDF/{PYMUPDF_VERSION}/
  MuPDF {MUPDF_VERSION}:
    https://github.com/ArtifexSoftware/mupdf


sv-ttk (as duas versões / both packages)
-----------------------------------------

O tema da janela é o sv-ttk {SV_TTK_VERSION} (Sun Valley ttk theme), de rdbende, sob a licença MIT:
  https://github.com/rdbende/Sun-Valley-ttk-theme

The window theme is sv-ttk {SV_TTK_VERSION} (Sun Valley ttk theme) by rdbende, under the MIT license:

  MIT License

  Copyright (c) rdbende <rdbende@proton.me>

  Permission is hereby granted, free of charge, to any person obtaining a copy
  of this software and associated documentation files (the "Software"), to deal
  in the Software without restriction, including without limitation the rights
  to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
  copies of the Software, and to permit persons to whom the Software is
  furnished to do so, subject to the following conditions:

  The above copyright notice and this permission notice shall be included in all
  copies or substantial portions of the Software.

  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
  IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
  FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
  AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
  LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
  OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
  SOFTWARE.


Somente no pacote em pasta (onedir) / Folder package (onedir) only
------------------------------------------------------------------

LibreOffice
-----------

O pacote em pasta traz, na pasta "libreoffice\", uma cópia do LibreOffice
26.8.0.3, da The Document Foundation. Ela é usada só para converter em PDF o
arquivo Word que o programa gera (o LibreOffice roda sem janela, num processo
separado). O programa NÃO é o LibreOffice nem é afiliado à The Document
Foundation; "LibreOffice" é marca da The Document Foundation.

The folder package ships, in the "libreoffice\" folder, a copy of LibreOffice
26.8.0.3 by The Document Foundation. It is used only to convert to PDF the Word
file this program generates (it runs headless, as a separate process). This
program is not LibreOffice and is not affiliated with The Document Foundation;
"LibreOffice" is a trademark of The Document Foundation.

Nenhum arquivo do LibreOffice foi modificado. Foram apenas REMOVIDOS arquivos
que a conversão Word -> PDF não usa (dicionários, idiomas da interface,
módulos de planilha, desenho e banco de dados, Python, etc.). Os binários que
ficaram são os originais da The Document Foundation, sem alteração.
Foram apenas ACRESCENTADAS, em libreoffice\program\, cópias das DLLs do runtime
do Visual C++ (msvcp140*, vcruntime140*, concrt140, vccorlib140) que o próprio
LibreOffice traz em libreoffice\System64\: sem elas, o soffice não abre num
Windows sem o VC++ Redistributable. Elas são Microsoft Distributable Code (ver
abaixo, "Runtime do Visual C++").

No LibreOffice file was modified. Files the Word -> PDF conversion does not use
were only REMOVED (dictionaries, interface languages, spreadsheet/drawing/
database modules, Python, etc.). The remaining binaries are the originals
from The Document Foundation, unmodified. Only copies were ADDED, in
libreoffice\program\, of the Visual C++ runtime DLLs (msvcp140*, vcruntime140*,
concrt140, vccorlib140) that LibreOffice itself ships in libreoffice\System64\:
without them soffice does not start on a Windows without the VC++ Redistributable.
They are Microsoft Distributable Code (see "Visual C++ runtime" below).


Runtime do Visual C++ / Visual C++ runtime
------------------------------------------

As DLLs msvcp140, msvcp140_1, msvcp140_2, msvcp140_atomic_wait,
msvcp140_codecvt_ids, vcruntime140, vcruntime140_1, vcruntime140_threads,
concrt140 e vccorlib140, em libreoffice\System64\ e libreoffice\program\, são
Microsoft Distributable Code, redistribuídas sem alteração conforme os termos
do runtime do Visual C++ da Microsoft (os mesmos do Microsoft Distributable
Code citado na seção do Python). Por isso o programa não exige o VC++
Redistributable instalado.
The DLLs above, in libreoffice\System64\ and libreoffice\program\, are Microsoft
Distributable Code, redistributed unmodified under the terms of the Microsoft
Visual C++ runtime (the same as the Microsoft Distributable Code cited in the
Python section). That is why the program does not require the VC++
Redistributable.


Licenças / Licenses
-------------------

  libreoffice\LICENSE.html
  libreoffice\license.txt      (o mesmo texto / the same text)
  libreoffice\NOTICE

- O LibreOffice é distribuído sob a Mozilla Public License, v. 2.0 (MPL 2.0).
  O texto completo está em license.txt / LICENSE.html.
  LibreOffice is made available under the Mozilla Public License, v. 2.0.
- Componentes de terceiros têm as suas licenças (LGPL, Apache 2.0, entre
  outras); os avisos exigidos estão em license.txt / LICENSE.html e NOTICE.
  Third-party components carry their own licenses (LGPL, Apache 2.0, among
  others); the required notices are in license.txt / LICENSE.html and NOTICE.
- As fontes incluídas (em libreoffice\share\fonts\truetype) têm cada uma a
  sua licença, com o texto em license.txt / LICENSE.html:
  The bundled fonts (in libreoffice\share\fonts\truetype) each carry their own
  license, with the text in license.txt / LICENSE.html:
    Caladea                                  Apache License 2.0
    Carlito, Liberation (Sans, Sans Narrow,
      Serif, Mono), Noto Sans, Noto Serif,
      Rubik                                  SIL Open Font License 1.1 (OFL)
    DejaVu (inclusive / including DejaVu
      Math TeX Gyre)                         licença da Bitstream Vera; as
                                             mudanças do DejaVu em domínio
                                             público / Bitstream Vera license;
                                             DejaVu changes in the public domain
    Linux Libertine G, Linux Biolinum G      GPL v2 com a exceção para fontes /
                                             GPL v2 with the font exception


Código-fonte / Source code
--------------------------

O código-fonte exato desta versão do LibreOffice é publicado pela The Document
Foundation:

  https://download.documentfoundation.org/libreoffice/src/26.8.0/
    libreoffice-26.8.0.3.tar.xz        (e a assinatura .asc)

Commit do build / build commit: bce0998afefdbc355585ca324285661a2170ba77

The exact source code of this LibreOffice version is published by The Document
Foundation at the address above.
"""


@dataclass(frozen=True)
class Component:
    """Um componente de terceiros nos avisos: nome, versão, licença e aviso de copyright."""
    name: str
    distribution: str | None
    version: str
    license: str
    copyright: str
    texts: tuple[str, ...] = ()
    scope: str = "onedir e onefile"
    note: str = ""


COMPONENTS: tuple[Component, ...] = (
    Component("python-docx", "python-docx", "1.2.0", "MIT", "Copyright (c) 2013 Steve Canny", ("python-docx",)),
    Component(
        "lxml (com libxml2 e libxslt, MIT, embutidos na roda)", "lxml", "6.1.3", "BSD-3-Clause",
        "Copyright (c) 2004 Infrae. All rights reserved.", ("lxml", "lxml-bundled"),
    ),
    Component(
        "Pillow (com as bibliotecas nativas da roda: brotli, FreeType, HarfBuzz, lcms2, libavif, libjpeg-turbo, libpng, "
        "libwebp, OpenJPEG, libtiff, xz e zlib-ng — os textos delas estão no arquivo de licença do Pillow)",
        "pillow", "12.3.0", "MIT-CMU", "Copyright © 1997-2011 by Secret Labs AB", ("pillow",),
    ),
    Component(
        "typing_extensions (dependência do python-docx)", "typing_extensions", "4.16.0", "PSF-2.0",
        "Python Software Foundation", ("typing_extensions",),
    ),
    Component(
        "sv-ttk", "sv-ttk", "2.6.1", "MIT", "Copyright (c) rdbende",
        note="o texto da licença está acima, na seção do sv-ttk",
    ),
    Component(
        "PyMuPDF / MuPDF", "pymupdf", "1.28.2", "AGPL-3.0 (dupla com licença comercial da Artifex)", "Artifex Software, Inc.",
        note="o aviso e o texto (AGPL v3) estão acima, na seção do PyMuPDF",
    ),
    Component(
        "Python (o interpretador e a biblioteca padrão, com o Tcl/Tk, o OpenSSL, o libffi, o bzip2 e as "
        "condições do runtime da Microsoft deste build para Windows)",
        None, "3.14", "PSF-2.0", "Copyright (c) 2001 Python Software Foundation; All Rights Reserved", ("python",),
        note="Tcl/Tk (BSD), OpenSSL (Apache-2.0), libffi (MIT), bzip2 (BSD) e o Microsoft Distributable Code "
             "(vcruntime140, msvcp140, ucrt) estão no texto abaixo, que é o LICENSE.txt do Python",
    ),
    Component(
        "Componentes incorporados ao Python (expat, zlib, libmpdec, Unicode, mimalloc, bindings do Zstandard e outros)",
        None, "3.14", "vários (MIT, zlib, BSD-2-Clause, Unicode-3.0…)", "ver o texto", ("python-incorporated",),
        note="os textos são os da seção 'Licenses and Acknowledgements for Incorporated Software' da documentação "
             "instalada do Python",
    ),
    Component(
        "libzstd (a biblioteca Zstandard, em _zstd.pyd)",
        None, "3.14", "BSD-3-Clause", "Copyright (c) Meta Platforms, Inc. and affiliates",
        note="o texto completo (seção 'For Zstandard software') está acima, no LICENSE.txt do Python",
    ),
    Component(
        "Bibliotecas nativas em domínio público: liblzma (_lzma.pyd) e libtommath (libtommath.dll)",
        None, "3.14", "domínio público (liblzma, libtommath)", "sem aviso de copyright exigido",
        note="domínio público: não há texto de licença a reproduzir",
    ),
    Component(
        "PyInstaller (o carregador do executável)", None, "6.22", "GPL-2.0-or-later com exceção especial",
        "PyInstaller Development Team",
        note="a exceção da licença permite distribuir, sob qualquer licença, programas gerados com o PyInstaller",
    ),
)

DEV_ONLY: dict[str, str] = {
    "altgraph": "ferramenta de empacotamento (PyInstaller)",
    "pefile": "ferramenta de empacotamento (PyInstaller)",
    "pywin32-ctypes": "ferramenta de empacotamento (PyInstaller)",
    "pyinstaller": "ferramenta de empacotamento; só o carregador entra (ver a entrada do PyInstaller)",
    "pyinstaller-hooks-contrib": "ferramenta de empacotamento (PyInstaller)",
    "packaging": "dependência do PyInstaller e do pytest; não é importada pelo programa",
    "setuptools": "ferramenta de construção; não é importada pelo programa",
    "pip": "ferramenta de instalação",
    "pytest": "só os testes",
    "iniconfig": "só os testes (dependência do pytest)",
    "pluggy": "só os testes (dependência do pytest)",
    "colorama": "só os testes (dependência do pytest no Windows)",
    "Pygments": "só os testes (dependência do pytest)",
    "pyflakes": "só desenvolvimento (verificação estática)",
    "pypdf": "extra pdfcheck: só confere PDFs gerados, nos testes e na ferramenta de empacotamento; o programa não o importa",
    "pdfplumber": "só os experimentos (experiments/pdf_controle); o programa não o importa",
    "pdfminer.six": "dependência do pdfplumber (experimentos)",
    "pypdfium2": "dependência do pdfplumber (experimentos)",
    "cryptography": "dependência do pdfminer.six (experimentos)",
    "cffi": "dependência do cryptography (experimentos)",
    "pycparser": "dependência do cffi (experimentos)",
    "charset-normalizer": "dependência do pdfminer.six (experimentos)",
    "exercise-formatter": "o próprio programa (AGPL-3.0-or-later)",
    "matplotlib": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "numpy": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "reportlab": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "contourpy": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "cycler": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "fonttools": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "kiwisolver": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "pyparsing": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "python-dateutil": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
    "tzdata": "só o gerador do corpus sintético (fora do repositório); o programa não o importa",
}


def _components_section() -> str:
    from exercise_formatter.pipeline.third_party_texts import TEXTS

    lines = [
        "Componentes de terceiros do pacote / Third-party components of the package",
        "-----------------------------------------------------------------------",
        "",
        "Cada componente abaixo vai no pacote em pasta (onedir) e no arquivo único (onefile), salvo onde dito.",
        "Os textos de licença vêm depois da lista, como estão nos arquivos de licença de cada um.",
        "Each component below ships in both packages unless stated; the license texts follow the list.",
        "",
    ]
    for component in COMPONENTS:
        lines.append(f"* {component.name}")
        lines.append(f"    versão / version: {component.version}   licença / license: {component.license}")
        lines.append(f"    {component.copyright}")
        if component.scope != "onedir e onefile":
            lines.append(f"    onde / where: {component.scope}")
        if component.note:
            lines.append(f"    {component.note}")
        lines.append("")
    for component in COMPONENTS:
        for key in component.texts:
            title = f"{component.name.split(' (')[0]} — {key}"
            lines += [f"======== Licença: {title} / License ========", "", TEXTS[key].rstrip(), "", ""]
    return "\n".join(lines).rstrip() + "\n\n\n"


_ONEDIR_ONLY = "Somente no pacote em pasta (onedir) / Folder package (onedir) only"
_head, _tail = _BASE.split(_ONEDIR_ONLY, 1)
NOTICES = _head + _components_section() + _ONEDIR_ONLY + _tail


def full_text() -> str:
    from exercise_formatter.pipeline.agpl_3_0 import TEXT

    return f"{NOTICES}\n\n{'=' * 78}\n\n{TEXT}"
