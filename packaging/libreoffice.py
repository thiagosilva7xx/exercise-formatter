"""Obtém e reduz a cópia do LibreOffice que vai dentro do pacote em pasta.

O PDF é o Word do gerador convertido pelo ``soffice --headless``. Para o
pacote não depender de uma instalação na máquina de destino, uma cópia do
LibreOffice vai em ``libreoffice/`` ao lado do executável — e só no pacote em
pasta (onedir): embutida num arquivo único (onefile), ela leva a abertura da
janela de ~1 s para ~6–13 s, porque o arquivo único se descompacta a cada
execução.

Esta ferramenta é o que produz essa cópia, de forma reproduzível:

1. **Extrai** o instalador oficial (MSI) com uma *instalação administrativa*
   (``msiexec /a``): só copia os arquivos para uma pasta, sem registro, sem
   atalhos e **sem exigir administrador** — o MSI normal falha com 1603 sem
   elevação. Nesta versão dá 1.504 MiB em 19.418 arquivos. As fontes que
   vêm junto ficam em ``Fonts/``, onde o LibreOffice não as lê: a ferramenta
   as **move** para ``share/fonts/truetype``, onde ele as registra ao iniciar
   (``relocate_fonts``).
2. **Reduz**: remove, um grupo por vez, o que a conversão Word → PDF não usa
   (dicionários, idiomas da interface, temas de ícones, Calc, Draw, Python…).
   Cada grupo é **testado**: os documentos do projeto são convertidos (com a
   mesma função que a exportação usa, com perfil novo) e comparados ao PDF da
   pasta completa em páginas, texto e fontes. Se algo muda, ou se a conversão
   quebra, o grupo **volta** e a ferramenta segue.
3. Confere o resultado contra ``libreoffice.lock.json`` e grava um manifesto.

O que ficou de fora do corte, e por quê, está em ``KEPT`` — em especial os
arquivos de licença, que nunca são removidos.

Uso: ``python packaging/build.py libreoffice`` (veja ``packaging/README.md``).
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = Path(__file__).resolve().parent / "libreoffice.lock.json"

# Os arquivos de licença da cópia. São a razão de a redistribuição estar em
# ordem (MPL 2.0, os avisos de terceiros e as fontes OFL), e nenhum grupo pode
# removê-los — ``apply_group`` recusa.
PROTECTED = ("LICENSE.html", "license.txt", "NOTICE")

# Os documentos do projeto usados para testar cada grupo: as provas de cada
# fixture, em 1 e em 2 colunas, geradas pelo próprio gerador.
TEST_FIXTURES = (
    "test_math.docx",  # equações (OMML)
    "test_images.docx",  # imagens (PNG e GIF)
    "test_mixed_styles.docx",  # equação, imagem, tachado, quebras
    "test_chemistry.docx",  # sobrescrito e subscrito
    "test_shifted_marks.docx",  # o mesmo, inferido de texto deslocado
    "test_exam.docx",  # prova comum com hiperlinks
)
TEST_COLUMNS = (1, 2)


# Onde a instalação administrativa deixa as fontes que vêm com o LibreOffice, e
# onde o LibreOffice as procura. No Windows ele só registra, ao iniciar, as de
# ``share/fonts/truetype`` e ``program/resource/common/fonts`` (a OpenSymbol);
# o instalador normal põe as outras na pasta de fontes do sistema, e a extração
# as deixa em ``Fonts/`` — onde nada as lê. Sem a mudança, uma fonte que só
# existe na cópia (a Rubik, por exemplo) saía no PDF como Times New Roman, e a
# Caladea pedida saía Cambria (a da Microsoft de mesma métrica).
# O runtime do Visual C++ que o ``soffice.exe``, o ``soffice.bin`` e as DLLs de ``program\`` importam. O LibreOffice o
# guarda só em ``System64\`` (e ``System\``), e o Windows procura as DLLs ao lado do executável: num Windows sem o VC++
# Redistributable, o conversor morria com 0xC0000135. O PC de build tem o runtime, então o teste de fumaça não via isso.
VC_RUNTIME_DLLS = (
    "msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_atomic_wait.dll", "msvcp140_codecvt_ids.dll",
    "vcruntime140.dll", "vcruntime140_1.dll", "vcruntime140_threads.dll", "concrt140.dll", "vccorlib140.dll",
)
VC_RUNTIME_REQUIRED = ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "vcruntime140.dll", "vcruntime140_1.dll")
EXTRACTED_FONTS_DIR = "Fonts"
FONTS_DIR = "share/fonts/truetype"


class ReductionError(RuntimeError):
    """A ferramenta não pôde continuar (arquivo ausente, conversão de referência
    que falha, instalador que não confere)."""


@dataclass(frozen=True)
class Group:
    """Um conjunto de arquivos removido de uma vez, e testado de uma vez.

    ``patterns`` são caminhos relativos à raiz da cópia, com curingas no
    último componente. ``keep`` são nomes (com curinga) que, dentre os
    casados, **ficam**.
    """

    name: str
    patterns: tuple[str, ...]
    why: str
    keep: tuple[str, ...] = ()


# Os grupos que passaram no teste da 26.8.0.3, na ordem em que foram aplicados.
GROUPS: tuple[Group, ...] = (
    Group(
        "instalador, créditos, readmes e ajuda",
        ("LO.msi", "CREDITS.fodt", "readmes", "help"),
        "o stub do MSI que a instalação administrativa deixa, e textos que o "
        "programa não lê",
    ),
    Group(
        "dicionários e extensões",
        ("share/extensions/*",),
        "verificação ortográfica e hifenização: a conversão importa um Word "
        "que já traz o texto, e não corrige nada (455 MiB)",
    ),
    Group(
        "idiomas da interface",
        ("program/resource/*",),
        "os textos da interface em 120 idiomas; o padrão (inglês) está no "
        "código, e `common` — que não é idioma — fica",
        keep=("common",),
    ),
    Group(
        "registro de idiomas",
        ("share/registry/res/*",),
        "configuração por idioma; ficam o inglês e o português",
        keep=("*en-US*", "*pt-BR*", "*pt_BR*", "*pt.xcd"),
    ),
    Group(
        "temas de ícones",
        ("share/config/images_*.zip",),
        "ícones da interface, que o modo sem janela não desenha",
    ),
    Group(
        "interface do Calc, Impress, Draw e Base",
        (
            "share/config/soffice.cfg/modules/scalc",
            "share/config/soffice.cfg/modules/simpress",
            "share/config/soffice.cfg/modules/sdraw",
            "share/config/soffice.cfg/modules/dbapp",
            "share/config/soffice.cfg/modules/dbbrowser",
            "share/config/soffice.cfg/modules/dbquery",
            "share/config/soffice.cfg/modules/dbrelation",
            "share/config/soffice.cfg/modules/dbtable",
            "share/config/soffice.cfg/modules/dbreport",
            "share/config/soffice.cfg/modules/sbibliography",
        ),
        "diálogos de outros módulos",
    ),
    Group(
        "registro do Calc, Impress, Draw e Base",
        (
            "share/registry/calc.xcd",
            "share/registry/impress.xcd",
            "share/registry/draw.xcd",
            "share/registry/base.xcd",
            "share/registry/reportbuilder.xcd",
            "share/registry/postgresql.xcd",
        ),
        "configuração de outros módulos",
    ),
    Group(
        "Draw/Impress",
        ("program/sdlo.dll", "program/sduilo.dll", "program/sddlo.dll"),
        "bibliotecas dos módulos de desenho e apresentação",
    ),
    Group(
        "Calc",
        (
            "program/sclo.dll",
            "program/scfiltlo.dll",
            "program/scuilo.dll",
            "program/scnlo.dll",
            "program/scdlo.dll",
        ),
        "bibliotecas da planilha. A `CoinMP.dll` (o solver) fica: sem ela o "
        "programa nem inicia (DLL não encontrada)",
    ),
    Group(
        "Base",
        (
            "program/dbplo.dll",
            "program/abplo.dll",
            "program/postgresql-sdbc-impllo.dll",
        ),
        "drivers de banco de dados. A `ifbclient.dll` (Firebird) fica: é "
        "dependência dura",
    ),
    Group(
        "Python",
        (
            "program/python-core-*",
            "program/python.exe",
            "program/python3.dll",
            "program/python313.dll",
            "program/pythonloader.py",
            "program/pythonloader.uno.ini",
            "program/pythonloaderlo.dll",
            "program/pyuno.pyd",
            "program/__pycache__",
        ),
        "scripts em Python dentro do LibreOffice (macros); a conversão não os usa",
    ),
    Group(
        "importador de PDF",
        ("program/xpdfimport.exe", "share/xpdfimport"),
        "abrir PDF; a conversão é o caminho inverso. A `pdfiumlo.dll` fica: é "
        "dependência dura",
    ),
    Group(
        "galeria, modelos, assistentes e autotexto",
        ("share/gallery", "share/template", "share/wizards", "share/autotext", "program/wizards"),
        "conteúdo de interface",
    ),
    Group("Java", ("program/classes",), "sem Java Runtime a pasta não é usada"),
    Group(
        "macros Basic, paletas, dtd e etiquetas",
        ("share/basic", "share/palette", "share/dtd", "share/labels"),
        "conteúdo de interface",
    ),
    Group(
        "fontes de escritas não latinas",
        (
            *(
                f"{FONTS_DIR}/{name}"
                for name in (
                    "Alef*", "Amiri*", "David*", "Frank*", "Miriam*", "Nachlieli*", "NotoKufi*",
                    "NotoNaskh*", "NotoSansArabic*", "NotoSansArmenian*", "NotoSansGeorgian*",
                    "NotoSansHebrew*", "NotoSansLao*", "NotoSansLisu*", "NotoSerifArmenian*",
                    "NotoSerifGeorgian*", "NotoSerifHebrew*", "NotoSerifLao*", "Reem*", "Scheherazade*",
                )
            ),
        ),
        "árabe, hebraico, armênio, georgiano e laosiano; as fontes latinas — em "
        "especial Caladea (a métrica da Cambria) e Carlito (a da Calibri) — ficam",
    ),
)

# O que foi tentado e **não** pode sair, na 26.8.0.3. Documentado aqui, e não
# apenas esquecido: cada um deu `0xC0000135` (DLL não encontrada) — é
# dependência dura de uma biblioteca que fica — ou mudou o PDF.
KEPT = {
    "program/CoinMP.dll": "dependência dura (o solver do Calc)",
    "program/ifbclient.dll": "dependência dura (Firebird)",
    "share/firebird": "vai junto com a ifbclient",
    "program/mwaw.dll": "dependência dura (importador de formatos legados)",
    "program/wps.dll": "dependência dura (importador do Works)",
    "program/etonyek.dll": "dependência dura (importador do iWork)",
    "program/staroffice.dll": "dependência dura (importador do StarOffice)",
    "program/wpd.dll": "dependência dura (importador do WordPerfect)",
    "program/wpg.dll": "dependência dura (gráficos do WordPerfect)",
    "program/pdfiumlo.dll": "dependência dura (PDFium)",
    "program/resource/common": "não é um idioma: sem ele a Math troca de fonte (SegoeUI no lugar de OpenSymbol)",
    "share/fonts/truetype (latinas)": "registradas pelo LibreOffice ao iniciar (ver `relocate_fonts`); "
    "Caladea e Carlito substituem a Cambria e a Calibri onde elas não existem",
    "LICENSE.html, license.txt, NOTICE": "licença (MPL 2.0, terceiros, fontes OFL): nunca removidos",
}


# --- o lock, o instalador --------------------------------------------------------


def load_lock(path: Path = LOCK_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def download_msi(lock: dict, destination: Path) -> Path:
    """Baixa o instalador oficial da versão do lock (e a assinatura ``.asc``)."""

    destination.parent.mkdir(parents=True, exist_ok=True)
    url = lock["msi"]["url"]
    print(f"baixando {url}")
    urllib.request.urlretrieve(url, destination)  # noqa: S310 (URL fixa, do lock)
    return destination


def verify_msi(msi: Path, lock: dict) -> list[str]:
    """Confere o instalador contra o lock. Devolve os avisos (lista vazia se
    tudo confere). O hash é o que identifica os bytes; a assinatura, quem os
    publicou."""

    warnings = []
    digest = sha256_of(msi)
    if digest != lock["msi"]["sha256"].upper():
        warnings.append(
            f"o SHA-256 do instalador ({digest}) não é o do lock "
            f"({lock['msi']['sha256']}): outra versão, ou um arquivo diferente"
        )
    if os.name == "nt":
        # O caminho vai dentro do script (entre aspas simples, com as aspas
        # duplicadas): o que se passa depois de -Command é juntado ao comando,
        # e não chega como $args.
        quoted = str(msi).replace("'", "''")
        script = (
            f"$s = Get-AuthenticodeSignature -LiteralPath '{quoted}'; "
            "$s.Status.ToString() + '|' + $s.SignerCertificate.Subject"
        )
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True, text=True, errors="replace", timeout=120,
            )
        except (OSError, subprocess.SubprocessError) as error:
            warnings.append(f"não foi possível conferir a assinatura do instalador ({error})")
            return warnings
        status, _, subject = result.stdout.strip().partition("|")
        if status != "Valid" or lock["msi"]["signer"] not in subject:
            warnings.append(f"a assinatura do instalador não é a esperada: {status} {subject}")
    return warnings


def administrative_install(msi: Path, target: Path) -> None:
    """Extrai o MSI para ``target`` sem instalar nada no sistema."""

    if os.name != "nt":
        raise ReductionError("a instalação administrativa (msiexec /a) só existe no Windows")
    if target.exists():
        shutil.rmtree(target)
    result = subprocess.run(
        ["msiexec", "/a", str(msi), "/qn", f"TARGETDIR={target}"],
        capture_output=True, text=True, timeout=1800,
    )
    if result.returncode != 0 or not (target / "program" / "soffice.exe").is_file():
        raise ReductionError(
            f"a instalação administrativa falhou (código {result.returncode}): {result.stdout} {result.stderr}"
        )


# --- a árvore ---------------------------------------------------------------------


def relocate_fonts(tree: Path) -> int:
    """**Move** (não copia) as fontes de ``Fonts/`` para ``share/fonts/truetype``,
    onde o LibreOffice as registra. Devolve quantas moveu; numa árvore já
    arrumada, 0. Recusa sobrescrever: uma fonte que já esteja no destino é
    duplicata, e não deveria existir."""

    source = tree / EXTRACTED_FONTS_DIR
    if not source.is_dir():
        return 0
    target = tree / FONTS_DIR
    files = sorted(p for p in source.iterdir() if p.is_file())
    clashes = [p.name for p in files if (target / p.name).exists()]
    if clashes:
        raise ReductionError(f"fontes já presentes em {FONTS_DIR}: {', '.join(clashes)}")
    target.mkdir(parents=True, exist_ok=True)
    for path in files:
        shutil.move(str(path), str(target / path.name))
    if any(source.iterdir()):
        raise ReductionError(f"{EXTRACTED_FONTS_DIR}/ tem subpastas que não são fontes: não foi removida")
    source.rmdir()
    return len(files)


def tree_size(folder: Path) -> tuple[int, int]:
    """(arquivos, bytes) de uma pasta."""

    files = total = 0
    for root, _, names in os.walk(folder):
        for name in names:
            try:
                total += os.path.getsize(os.path.join(root, name))
                files += 1
            except OSError:
                pass
    return files, total


def expand(tree: Path, group: Group) -> list[Path]:
    """Os itens de ``tree`` que o grupo remove: cada padrão casa o último
    componente com curinga dentro da pasta indicada, e o que casa com
    ``keep`` fica."""

    found: list[Path] = []
    for pattern in group.patterns:
        parent, _, name = pattern.rpartition("/")
        base = tree / parent if parent else tree
        if not base.is_dir():
            continue
        for item in sorted(base.iterdir()):
            if fnmatch.fnmatch(item.name, name) and not any(
                fnmatch.fnmatch(item.name, kept) for kept in group.keep
            ):
                found.append(item)
    return found


def apply_group(tree: Path, group: Group, backup: Path) -> list[Path]:
    """Move para ``backup`` o que o grupo remove (e não apaga: assim dá para
    voltar). Recusa tocar nos arquivos de licença."""

    items = expand(tree, group)
    for item in items:
        if item.parent == tree and item.name in PROTECTED:
            raise ReductionError(f"o grupo '{group.name}' removeria {item.name}, que é licença")
    for item in items:
        target = backup / item.relative_to(tree)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(item), str(target))
    return items


def restore_group(tree: Path, items: Sequence[Path], backup: Path) -> None:
    for item in items:
        source = backup / item.relative_to(tree)
        item.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(item))


# --- os documentos de teste e a comparação -------------------------------------------


def build_test_documents(folder: Path, extra: Sequence[Path] = ()) -> list[Path]:
    """Gera a prova de cada fixture em 1 e em 2 colunas (com o gerador do
    projeto) e copia os documentos extras (uma prova real, por exemplo)."""

    sys.path.insert(0, str(ROOT / "src"))
    from exercise_formatter.output.docx_writer import ExamLayout, write_docx
    from exercise_formatter.pipeline.pipeline import run_docx

    folder.mkdir(parents=True, exist_ok=True)
    documents = []
    for name in TEST_FIXTURES:
        document = run_docx(ROOT / "tests" / "fixtures" / "docx" / name)
        for columns in TEST_COLUMNS:
            path = folder / f"{Path(name).stem}_{columns}col.docx"
            write_docx(document, path, ExamLayout(columns=columns))
            documents.append(path)
    for path in extra:
        copy = folder / f"extra_{Path(path).name}"
        shutil.copyfile(path, copy)
        documents.append(copy)
    return documents


def signature(pdf: Path) -> dict:
    """O que se compara entre dois PDFs: páginas, texto (sem espaços
    repetidos), fontes usadas e tamanho."""

    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise ReductionError(
            'a ferramenta lê os PDFs com o pypdf: pip install "exercise-formatter[pdfcheck]"'
        ) from error
    reader = PdfReader(str(pdf))
    text = " ".join(" ".join((page.extract_text() or "").split()) for page in reader.pages)
    fonts = set()
    for page in reader.pages:
        for key in ((page.get("/Resources") or {}).get("/Font") or {}):
            base = str(page["/Resources"]["/Font"][key].get_object().get("/BaseFont", ""))
            fonts.add(base.split("+")[-1])
    return {
        "pages": len(reader.pages),
        "text": hashlib.sha1(text.encode("utf-8")).hexdigest(),
        "chars": len(text),
        "fonts": sorted(fonts),
        "kb": pdf.stat().st_size / 1024,
    }


def compare(reference: dict, other: dict) -> list[str]:
    """As diferenças entre duas assinaturas (lista vazia se são iguais)."""

    differences = []
    for name, a in reference.items():
        b = other[name]
        if a["pages"] != b["pages"]:
            differences.append(f"{name}: páginas {a['pages']} -> {b['pages']}")
        if a["text"] != b["text"]:
            differences.append(f"{name}: texto diferente ({a['chars']} -> {b['chars']} caracteres)")
        if a["fonts"] != b["fonts"]:
            differences.append(f"{name}: fontes {a['fonts']} -> {b['fonts']}")
        if abs(a["kb"] - b["kb"]) > 0.05 * a["kb"] + 3:
            differences.append(f"{name}: PDF de {a['kb']:.0f} para {b['kb']:.0f} KB")
    return differences


def convert_all(soffice: Path, documents: Sequence[Path], out_dir: Path, timeout: int = 150) -> dict | str:
    """Converte os documentos com a mesma função que a exportação usa (perfil
    novo a cada um). Devolve {nome: assinatura}, ou o motivo da falha."""

    sys.path.insert(0, str(ROOT / "src"))
    from exercise_formatter.output.pdf_writer import convert_docx_to_pdf

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    signatures = {}
    for document in documents:
        pdf = out_dir / (document.stem + ".pdf")
        try:
            convert_docx_to_pdf(document, pdf, soffice=soffice, timeout=timeout)
        except OSError as error:
            return f"{document.name}: {error}"
        signatures[document.stem] = signature(pdf)
    return signatures


# --- a redução ------------------------------------------------------------------------


@dataclass
class GroupResult:
    name: str
    kept_out: bool  # o grupo foi removido e ficou removido
    saved_bytes: int = 0
    detail: str = ""


@dataclass
class Report:
    results: list[GroupResult] = field(default_factory=list)
    files: int = 0
    bytes: int = 0
    warnings: list[str] = field(default_factory=list)


def reduce_tree(
    full_tree: Path,
    reduced_tree: Path,
    documents: Sequence[Path],
    work: Path,
    *,
    fast: bool = False,
    groups: Sequence[Group] = GROUPS,
    log: Callable[[str], None] = print,
) -> Report:
    """Copia ``full_tree`` para ``reduced_tree`` e aplica os grupos, testando
    cada um. Com ``fast``, aplica todos e testa **uma vez**, no fim (se falhar,
    não diz qual grupo)."""

    reference = convert_all(full_tree / "program" / "soffice.exe", documents, work / "pdf_reference")
    if isinstance(reference, str):
        raise ReductionError(f"a conversão de referência (pasta completa) falhou: {reference}")

    if reduced_tree.exists():
        shutil.rmtree(reduced_tree)
    shutil.copytree(full_tree, reduced_tree)
    backup = work / "backup"
    if backup.exists():
        shutil.rmtree(backup)
    soffice = reduced_tree / "program" / "soffice.exe"
    report = Report()

    def verify(label: str) -> str | None:
        outcome = convert_all(soffice, documents, work / "pdf_reduced")
        if isinstance(outcome, str):
            return outcome
        differences = compare(reference, outcome)
        return "; ".join(differences[:3]) if differences else None

    for group in groups:
        before = tree_size(reduced_tree)[1]
        items = apply_group(reduced_tree, group, backup)
        if not items:
            log(f"[{group.name}] nada a remover")
            report.results.append(GroupResult(group.name, False, 0, "nada a remover"))
            continue
        saved = before - tree_size(reduced_tree)[1]
        if fast:
            report.results.append(GroupResult(group.name, True, saved))
            log(f"[{group.name}] removido (-{saved / 1048576:.1f} MiB)")
            continue
        problem = verify(group.name)
        if problem is None:
            report.results.append(GroupResult(group.name, True, saved))
            log(f"[{group.name}] mantido (-{saved / 1048576:.1f} MiB)")
        else:
            restore_group(reduced_tree, items, backup)
            report.results.append(GroupResult(group.name, False, 0, problem))
            report.warnings.append(f"o grupo '{group.name}' foi revertido: {problem}")
            log(f"[{group.name}] REVERTIDO: {problem}")
    if fast:
        problem = verify("final")
        if problem is not None:
            raise ReductionError(f"a cópia reduzida falhou no teste final (use sem --fast para ver qual grupo): {problem}")
    report.files, report.bytes = tree_size(reduced_tree)
    return report


def check_against_lock(report: Report, lock: dict) -> list[str]:
    expected = lock["reduced"]
    warnings = []
    if (report.files, report.bytes) != (expected["files"], expected["bytes"]):
        warnings.append(
            f"a cópia reduzida tem {report.files} arquivos e {report.bytes} bytes; o lock "
            f"({lock['version']}) tem {expected['files']} e {expected['bytes']}"
        )
    return warnings


def write_manifest(path: Path, lock: dict, msi: Path, report: Report) -> None:
    path.write_text(
        json.dumps(
            {
                "version": lock["version"],
                "buildid": lock["buildid"],
                "msi_sha256": sha256_of(msi),
                "source": lock["source"]["url"] + lock["source"]["tarball"],
                "files": report.files,
                "bytes": report.bytes,
                "groups": [
                    {"name": r.name, "removed": r.kept_out, "saved_bytes": r.saved_bytes, "detail": r.detail}
                    for r in report.results
                ],
                "warnings": report.warnings,
                "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def build_libreoffice(
    msi: Path,
    output: Path,
    work: Path,
    *,
    extra_documents: Sequence[Path] = (),
    fast: bool = False,
    allow_unverified: bool = False,
    log: Callable[[str], None] = print,
) -> Report:
    """O caminho inteiro: confere o MSI, extrai, reduz e confere o resultado.
    A cópia pronta fica em ``output`` (uma pasta ``libreoffice``).

    Um instalador que não confere com o lock (o SHA-256 diverge, ou a assinatura Authenticode não é a esperada)
    **aborta** com ``ReductionError`` antes de qualquer ``msiexec``: o que se extrai vai dentro do pacote que se
    distribui. Só ``allow_unverified`` (``--allow-unverified``) deixa seguir, com um aviso forte no relatório."""

    lock = load_lock()
    problems = verify_msi(msi, lock)
    if problems and not allow_unverified:
        raise ReductionError(
            "o instalador não foi verificado contra o lock: " + "; ".join(problems)
            + ". Nada foi extraído. Baixe o instalador oficial de novo (--download) ou, por sua conta e risco, "
            "use --allow-unverified"
        )
    warnings = [f"INSTALADOR NÃO VERIFICADO (seguiu por --allow-unverified): {problem}" for problem in problems]
    for warning in warnings:
        log(f"AVISO: {warning}")
    work.mkdir(parents=True, exist_ok=True)
    full = work / "completa"
    log("extraindo o instalador (instalação administrativa)...")
    administrative_install(msi, full)
    # Antes da conversão de referência: a pasta completa e a reduzida têm de
    # ter as fontes no mesmo lugar, o que o LibreOffice registra.
    log(f"{relocate_fonts(full)} fontes movidas de {EXTRACTED_FONTS_DIR}/ para {FONTS_DIR}/")
    documents = build_test_documents(work / "documentos", extra_documents)
    log(f"{len(documents)} documentos de teste; reduzindo...")
    reduced = work / "reduzida"
    report = reduce_tree(full, reduced, documents, work, fast=fast, log=log)
    report.warnings = warnings + report.warnings + check_against_lock(report, lock)
    if output.exists():
        shutil.rmtree(output)
    shutil.copytree(reduced, output)
    write_manifest(output.parent / "libreoffice.manifest.json", lock, msi, report)
    return report


def install_into_onedir(onedir: Path, libreoffice: Path, notices: Path) -> None:
    """Copia a cópia reduzida para ``libreoffice/`` ao lado do executável da
    pasta ``onedir``, e o arquivo de avisos para a raiz dela.

    Só o onedir: uma pasta com ``Provarq.exe`` e nada mais que isso.
    O arquivo único não é uma pasta, e não passa por aqui.
    """

    if not onedir.is_dir() or not (onedir / "Provarq.exe").is_file():
        raise ReductionError(f"{onedir} não é a pasta de um onedir (sem Provarq.exe)")
    if not (libreoffice / "program" / "soffice.exe").is_file():
        raise ReductionError(f"{libreoffice} não é uma cópia do LibreOffice (sem program/soffice.exe)")
    for name in PROTECTED:
        if not (libreoffice / name).is_file():
            raise ReductionError(f"a cópia não tem {name}: a licença precisa ir junto")
    if (libreoffice / EXTRACTED_FONTS_DIR).exists() or not (libreoffice / FONTS_DIR / "Caladea-Regular.ttf").is_file():
        raise ReductionError(
            f"as fontes da cópia não estão em {FONTS_DIR}, onde o LibreOffice as registra (ver relocate_fonts)"
        )
    if not notices.is_file():
        raise ReductionError(f"arquivo de avisos não encontrado: {notices}")

    target = onedir / "libreoffice"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(libreoffice, target)
    shutil.copyfile(notices, onedir / notices.name)
    if tree_size(target) != tree_size(libreoffice):
        raise ReductionError("a cópia para o onedir não ficou igual à original")
    bundle_vc_runtime(target)  # depois da conferência: são arquivos acrescentados, copiados do System64 da própria cópia


def bundle_vc_runtime(libreoffice: Path) -> list[str]:
    """Copia as DLLs do runtime do Visual C++ de ``System64\\`` (as x64 que o próprio LibreOffice traz, e não as do
    ``System32`` do PC de build) para ``program\\``, ao lado do ``soffice.exe``. Devolve os nomes copiados. As cinco
    principais (``VC_RUNTIME_REQUIRED``) são obrigatórias; as outras, só se existirem em ``System64\\``."""

    source, target = libreoffice / "System64", libreoffice / "program"
    missing = [name for name in VC_RUNTIME_REQUIRED if not (source / name).is_file()]
    if missing:
        raise ReductionError(f"o runtime do Visual C++ não está em {source}: faltam {', '.join(missing)}")
    copied = []
    for name in VC_RUNTIME_DLLS:
        if (source / name).is_file():
            shutil.copyfile(source / name, target / name)
            copied.append(name)
    return copied


def smoke_test(onedir: Path, lock: dict) -> str:
    """Converte um documento mínimo em PDF com o ``soffice`` que está **no
    onedir**, por caminho explícito e com a mesma função que a exportação usa
    (perfil novo, tempo limite, árvore de processos encerrada). Devolve uma
    linha de resumo.

    Não usa ``soffice --version``: com ``--headless`` o programa não sai por
    conta própria, e só o lançador seria encerrado no tempo limite.
    """

    import docx  # a dependência do gerador de Word: já está no ambiente de build

    sys.path.insert(0, str(ROOT / "src"))
    from exercise_formatter.output.pdf_writer import convert_docx_to_pdf

    soffice = onedir / "libreoffice" / "program" / "soffice.exe"
    with tempfile.TemporaryDirectory(prefix="exercise_formatter_smoke_", ignore_cleanup_errors=True) as work:
        source = Path(work) / "fumaca.docx"
        document = docx.Document()
        document.add_paragraph("Teste de fumaça do conversor embutido.")
        document.save(str(source))
        pdf = Path(work) / "fumaca.pdf"
        try:
            convert_docx_to_pdf(source, pdf, soffice=soffice, timeout=180)
        except OSError as error:
            raise ReductionError(f"o soffice do onedir não converteu o documento de teste: {error}") from error
        return f"{soffice.parent.parent.name}: converteu um documento em PDF ({pdf.stat().st_size} bytes), versão do lock {lock['version']}"
