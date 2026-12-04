from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path

from exercise_formatter.domain.models import ExerciseDocument
from exercise_formatter.output.docx_writer import (
    ExamItem,
    ExamLayout,
    ItemKey,
    write_docx,
    write_exam,
)

EMBEDDED_SOFFICE = Path("libreoffice") / "program" / "soffice.exe"

DEFAULT_TIMEOUT_SECONDS = 120

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class PdfExportUnavailable(ImportError):
    """Não há LibreOffice utilizável neste contexto."""


class PdfExportError(OSError):
    """A conversão foi tentada e falhou (código de saída, PDF que não saiu, tempo limite)."""


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def unavailable_message(frozen: bool | None = None) -> str:
    if frozen is None:
        frozen = is_frozen()
    if frozen:
        return (
            "esta versão do programa não inclui a exportação em PDF: a pasta "
            "'libreoffice' não está ao lado do executável. A exportação em PDF só "
            "existe na versão em pasta (onedir), que traz o conversor embutido; a "
            "versão em arquivo único (onefile) não a inclui"
        )
    return (
        "a exportação em PDF precisa do LibreOffice, que não foi encontrado no PATH "
        "nem nas pastas de instalação padrão. Instale o LibreOffice ou coloque o "
        "'soffice' no PATH (a versão em pasta do programa já o traz embutido)"
    )


def _standard_paths(environ: Mapping[str, str]) -> list[Path]:
    paths = []
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        base = environ.get(variable)
        if base:
            paths.append(Path(base) / "LibreOffice" / "program" / "soffice.exe")
    paths.append(Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"))
    paths.append(Path("/usr/bin/soffice"))
    return paths


def find_soffice(
    *,
    frozen: bool | None = None,
    app_dir: Path | None = None,
    which: Callable[[str], str | None] = shutil.which,
    environ: Mapping[str, str] | None = None,
) -> Path | None:

    if frozen is None:
        frozen = is_frozen()
    if app_dir is None and frozen:
        app_dir = Path(sys.executable).resolve().parent
    if app_dir is not None:
        embedded = Path(app_dir) / EMBEDDED_SOFFICE
        if embedded.is_file():
            return embedded
    if frozen:
        return None

    for name in ("soffice.exe", "soffice"):
        found = which(name)
        if found:
            return Path(found)
    for candidate in _standard_paths(os.environ if environ is None else environ):
        if candidate.is_file():
            return candidate
    return None


def require_soffice(soffice: Path | str | None = None) -> Path:
    if soffice is not None:
        return Path(soffice)
    found = find_soffice()
    if found is None:
        raise PdfExportUnavailable(unavailable_message())
    return found


def _kill_process_tree(process: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            capture_output=True,
            stdin=subprocess.DEVNULL,
            creationflags=_CREATE_NO_WINDOW,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        process.kill()
    except OSError:
        pass


def _run(command: Sequence[str], timeout: float) -> tuple[int, str]:
    process = subprocess.Popen(
        list(command),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        creationflags=_CREATE_NO_WINDOW,
        start_new_session=os.name != "nt",
    )
    try:
        _, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_process_tree(process)
        try:
            process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        raise PdfExportError(
            f"a conversão para PDF passou de {timeout:g} s e foi interrompida"
        ) from None
    finally:
        if process.poll() is None:
            _kill_process_tree(process)
    return process.returncode, (stderr or "").strip()


def convert_docx_to_pdf(
    docx_path: Path | str,
    pdf_path: Path | str,
    *,
    soffice: Path | str | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> None:

    soffice_path = require_soffice(soffice)
    docx_path, pdf_path = Path(docx_path).resolve(), Path(pdf_path).resolve()

    with tempfile.TemporaryDirectory(
        prefix="exercise_formatter_pdf_", ignore_cleanup_errors=True
    ) as work:
        work_dir = Path(work)
        out_dir = work_dir / "saida"
        out_dir.mkdir()
        profile = work_dir / "perfil"
        code, error = _run(
            [
                str(soffice_path),
                "--headless",
                "--norestore",
                "--nolockcheck",
                "--nodefault",
                f"-env:UserInstallation={profile.as_uri()}",
                "--convert-to",
                "pdf",
                "--outdir",
                str(out_dir),
                str(docx_path),
            ],
            timeout,
        )
        produced = out_dir / (docx_path.stem + ".pdf")
        if code != 0 or not produced.is_file() or produced.stat().st_size == 0:
            detail = f": {error}" if error else ""
            raise PdfExportError(
                f"a conversão para PDF falhou (código de saída {code}){detail}"
            )
        if produced.read_bytes()[:5] != b"%PDF-":
            raise PdfExportError("a conversão para PDF não produziu um PDF válido")

        partial = pdf_path.with_name(pdf_path.name + ".parcial")
        try:
            shutil.copyfile(produced, partial)
            os.replace(partial, pdf_path)
        finally:
            partial.unlink(missing_ok=True)


def _export(
    pdf_path: Path | str,
    make_docx: Callable[[Path], None],
    soffice: Path | str | None,
    timeout: float,
) -> None:
    soffice_path = require_soffice(soffice)
    with tempfile.TemporaryDirectory(
        prefix="exercise_formatter_docx_", ignore_cleanup_errors=True
    ) as work:
        docx_path = Path(work) / "prova.docx"
        make_docx(docx_path)
        convert_docx_to_pdf(docx_path, pdf_path, soffice=soffice_path, timeout=timeout)


def write_pdf(
    document: ExerciseDocument,
    path: Path | str,
    layout: ExamLayout | None = None,
    strip_formatting: Mapping[ItemKey, Iterable[str]] | None = None,
    *,
    soffice: Path | str | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    model=None,
) -> None:

    _export(
        path,
        lambda docx_path: write_docx(document, docx_path, layout, strip_formatting, model=model),
        soffice,
        timeout,
    )


def write_exam_pdf(
    items: Sequence[ExamItem],
    path: Path | str,
    layout: ExamLayout | None = None,
    preambles: Sequence[ExerciseDocument] = (),
    strip_formatting: Mapping[ItemKey, Iterable[str]] | None = None,
    *,
    soffice: Path | str | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    model=None,
) -> None:

    _export(
        path,
        lambda docx_path: write_exam(items, docx_path, layout, preambles, strip_formatting, model=model),
        soffice,
        timeout,
    )
