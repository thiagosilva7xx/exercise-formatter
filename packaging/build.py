"""Os builds do Exercise Formatter, em um lugar só e reproduzíveis.

    python packaging/build.py libreoffice [--msi ARQ.msi | --download] [--fast]
    python packaging/build.py onedir
    python packaging/build.py onefile

- ``libreoffice`` produz a cópia reduzida do LibreOffice em ``build/libreoffice``
  (ver ``packaging/libreoffice.py`` e ``packaging/README.md``). É lento e roda
  uma vez por versão do LibreOffice, não a cada build.
- ``onedir`` constrói o pacote em pasta com o PyInstaller e, no pós-build,
  **copia a pasta** ``libreoffice/`` para ao lado do executável (não é
  ``--add-data``: não são módulos Python). É o único pacote com exportação em PDF.
- ``onefile`` constrói o arquivo único com o PyInstaller e **nada mais**: não
  recebe o LibreOffice, em nenhuma hipótese. Embutir a cópia num arquivo único
  leva a abertura da janela de ~1 s para ~6–13 s.

Os avisos de terceiros têm uma fonte só, ``exercise_formatter.pipeline.third_party``:
o onedir recebe ``THIRD_PARTY_NOTICES.txt`` e ``LICENSE-AGPL-3.0.txt`` gerados
dali; o onefile não leva arquivo ao lado, e os imprime com ``--licenses``.

Os comandos do PyInstaller são os do README.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))

import libreoffice as lo  # noqa: E402

from exercise_formatter.pipeline import agpl_3_0, third_party  # noqa: E402

BUILD = ROOT / "build"
DIST = ROOT / "dist"
LIBREOFFICE_OUTPUT = BUILD / "libreoffice"
LIBREOFFICE_WORK = BUILD / "libreoffice-work"
NOTICES = BUILD / "THIRD_PARTY_NOTICES.txt"
ONEDIR = DIST / "onedir" / "Provarq"
ONEFILE = DIST / "onefile" / "Provarq.exe"


# Pacotes que o programa não importa, mas que o PyInstaller embute quando estão instalados no ambiente de build
# (imports opcionais do PyMuPDF e do Pillow). Não têm aviso de licença no pacote e não devem entrar nele.
EXCLUDED_MODULES = ("numpy", "fontTools", "charset_normalizer")


def pyinstaller_command(kind: str) -> list[str]:
    """O comando do PyInstaller para ``kind`` (``onedir`` ou ``onefile``), o
    mesmo do README. Note o que **não** há aqui: nenhum ``--add-data``."""

    if kind not in ("onedir", "onefile"):
        raise ValueError(f"tipo de build desconhecido: {kind}")
    return [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", f"--{kind}",
        "--name", "Provarq", "--paths", "src",
        "--distpath", f"dist/{kind}", "--workpath", f"build/{kind}",
        *(part for module in EXCLUDED_MODULES for part in ("--exclude-module", module)),
        "src/exercise_formatter/gui.py",
    ]


def run_pyinstaller(kind: str) -> None:
    subprocess.run(pyinstaller_command(kind), cwd=ROOT, check=True)


def build_onedir(release: bool = False) -> int:
    check_release(release)
    if not (LIBREOFFICE_OUTPUT / "program" / "soffice.exe").is_file():
        print(
            "erro: a cópia reduzida do LibreOffice não existe em build/libreoffice. "
            "Rode antes: python packaging/build.py libreoffice",
            file=sys.stderr,
        )
        return 1
    # Uma cópia feita antes de ``relocate_fonts`` existir tem as fontes em
    # ``Fonts/``; numa já arrumada, não move nada.
    moved = lo.relocate_fonts(LIBREOFFICE_OUTPUT)
    if moved:
        print(f"{moved} fontes movidas para {lo.FONTS_DIR}/ em {LIBREOFFICE_OUTPUT}")
    run_pyinstaller("onedir")
    write_notices(NOTICES)
    lo.install_into_onedir(ONEDIR, LIBREOFFICE_OUTPUT, NOTICES)
    (ONEDIR / third_party.LICENSE_FILE).write_text(agpl_3_0.TEXT, encoding="utf-8", newline="\n")
    version = lo.smoke_test(ONEDIR, lo.load_lock())
    files, size = lo.tree_size(ONEDIR)
    print(f"onedir pronto: {ONEDIR} ({files} arquivos, {size / 1048576:.1f} MiB)")
    print(f"soffice embutido: {version}")
    return 0


def write_notices(path: Path) -> None:
    """Grava os avisos de terceiros (a mesma fonte do ``--licenses``) e
    avisa se o endereço do código-fonte do projeto ainda é o marcador."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(third_party.NOTICES, encoding="utf-8", newline="\n")
    warn_if_source_url_is_a_placeholder()


def source_url_is_a_placeholder() -> bool:
    return third_party.PROJECT_SOURCE_URL.startswith("<")


def check_release(release: bool) -> None:
    """Com ``--release``, um endereço do código-fonte que ainda é o marcador é **erro**, antes de construir
    qualquer coisa: os avisos de terceiros de um pacote que se distribui têm de apontar para o código-fonte
    (a AGPL). Sem a flag, continua só um aviso."""

    if release and source_url_is_a_placeholder():
        raise lo.ReductionError(
            "o endereço do código-fonte nos avisos de terceiros (third_party.PROJECT_SOURCE_URL) ainda é um "
            "marcador, e um build com --release não pode sair assim: preencha o endereço, ou construa sem --release"
        )


def warn_if_source_url_is_a_placeholder() -> None:
    if source_url_is_a_placeholder():
        print(
            "aviso: o endereço do código-fonte do projeto nos avisos de terceiros ainda é "
            "um marcador (third_party.PROJECT_SOURCE_URL); preencha antes de distribuir",
            file=sys.stderr,
        )


def build_onefile(release: bool = False) -> int:
    check_release(release)
    run_pyinstaller("onefile")
    warn_if_source_url_is_a_placeholder()
    stray = ONEFILE.parent / "libreoffice"
    if stray.exists():
        # Sobra de um teste manual: o arquivo único não usa nem deve ter isso.
        print(f"aviso: {stray} existe ao lado do onefile; removendo", file=sys.stderr)
        shutil.rmtree(stray)
    print(f"onefile pronto: {ONEFILE} ({ONEFILE.stat().st_size / 1048576:.1f} MiB)")
    return 0


def build_libreoffice(args: argparse.Namespace) -> int:
    lock = lo.load_lock()
    msi = Path(args.msi) if args.msi else LIBREOFFICE_WORK / lock["msi"]["file"]
    if args.download or not msi.exists():
        if not args.download and not args.msi:
            print(f"o instalador não está em {msi}; baixando (use --msi para indicar outro)")
        lo.download_msi(lock, msi)
    report = lo.build_libreoffice(
        msi,
        LIBREOFFICE_OUTPUT,
        LIBREOFFICE_WORK,
        extra_documents=[Path(p) for p in args.extra],
        fast=args.fast,
        allow_unverified=args.allow_unverified,
    )
    print(f"cópia reduzida em {LIBREOFFICE_OUTPUT}: {report.files} arquivos, {report.bytes / 1048576:.1f} MiB")
    for warning in report.warnings:
        print(f"aviso: {warning}", file=sys.stderr)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    libreoffice = commands.add_parser("libreoffice", help="produz a cópia reduzida do LibreOffice")
    libreoffice.add_argument("--msi", help="o instalador .msi já baixado")
    libreoffice.add_argument("--download", action="store_true", help="baixa o instalador da versão do lock")
    libreoffice.add_argument(
        "--fast", action="store_true", help="aplica todos os grupos e testa uma vez, no fim"
    )
    libreoffice.add_argument(
        "--allow-unverified", action="store_true",
        help="segue mesmo se o instalador não confere com o lock (SHA-256 ou assinatura): por sua conta e risco",
    )
    libreoffice.add_argument(
        "--extra", nargs="*", default=[], metavar="DOCX",
        help="documentos reais a mais para o teste (uma prova de verdade)",
    )
    for name, text in (
        ("onedir", "constrói o pacote em pasta, com o LibreOffice embutido"),
        ("onefile", "constrói o arquivo único, sem o LibreOffice"),
    ):
        commands.add_parser(name, help=text).add_argument(
            "--release", action="store_true",
            help="build de lançamento: um endereço do código-fonte ainda marcador nos avisos vira erro",
        )
    args = parser.parse_args(argv)

    try:
        if args.command == "libreoffice":
            return build_libreoffice(args)
        if args.command == "onedir":
            return build_onedir(args.release)
        return build_onefile(args.release)
    except lo.ReductionError as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
