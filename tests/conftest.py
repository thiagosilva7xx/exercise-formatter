"""Ajudas compartilhadas pelos testes.

``fake_soffice`` é um ``soffice`` de mentira: um lançador (``.cmd`` no Windows,
``sh`` no resto) que chama um script Python, como o ``soffice.exe`` real chama
o ``soffice.bin``. Ele aceita os mesmos argumentos da conversão para PDF e
tem modos de falha e de travamento, escolhidos por ``set_mode``. Assim a
exportação em PDF é testada sem exigir o LibreOffice instalado no ambiente
(nem na integração contínua).
"""

import json
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

_FAKE_SCRIPT = textwrap.dedent(
    '''
    import json, os, subprocess, sys, time
    from pathlib import Path

    aqui = Path(__file__).resolve().parent
    modo = (aqui / "modo.txt").read_text(encoding="utf-8").strip() if (aqui / "modo.txt").exists() else "ok"
    args = sys.argv[1:]
    saida = Path(args[args.index("--outdir") + 1])
    entrada = Path(args[-1])
    perfil_uri = next((a.split("=", 1)[1] for a in args if a.startswith("-env:UserInstallation=")), None)
    n = len(list(aqui.glob("docx_*.docx"))) + 1
    with (aqui / "chamadas.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({
            "argv": args, "saida": str(saida), "entrada": str(entrada), "perfil_uri": perfil_uri,
            "cwd": os.getcwd(), "modo": modo, "pid": os.getpid(),
            "entrada_existe": entrada.exists(),
        }) + "\\n")
    if entrada.exists():
        (aqui / f"docx_{n}.docx").write_bytes(entrada.read_bytes())
    if modo == "hang":
        # Como o soffice.exe e o soffice.bin: um filho que também não termina.
        filho = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"])
        (aqui / "pids.txt").write_text(f"{os.getpid()} {filho.pid}", encoding="utf-8")
        time.sleep(300)
        sys.exit(0)
    if modo == "fail":
        sys.stderr.write("falha simulada do conversor")
        sys.exit(3)
    if modo == "nopdf":
        sys.exit(0)
    alvo = saida / (entrada.stem + ".pdf")
    if modo == "failpdf":
        # Sai com erro, mas deixa um PDF (que pode estar pela metade).
        alvo.write_bytes(b"%PDF-1.4\\n%pela metade\\n")
        sys.stderr.write("erro depois de escrever o PDF")
        sys.exit(1)
    if modo == "empty":
        alvo.write_bytes(b"")
    elif modo == "badpdf":
        alvo.write_bytes(b"isto nao e um pdf")
    else:
        alvo.write_bytes(b"%PDF-1.4\\n%simulado\\n")
    sys.exit(0)
    '''
)


class FakeSoffice:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "fake_soffice.py").write_text(_FAKE_SCRIPT, encoding="utf-8")
        if os.name == "nt":
            self.path = folder / "soffice.cmd"
            self.path.write_text(
                f'@echo off\r\n"{sys.executable}" "{folder / "fake_soffice.py"}" %*\r\n',
                encoding="oem",
            )
        else:
            self.path = folder / "soffice"
            self.path.write_text(
                f'#!/bin/sh\nexec "{sys.executable}" "{folder / "fake_soffice.py"}" "$@"\n',
                encoding="utf-8",
            )
            self.path.chmod(0o755)

    def set_mode(self, mode: str) -> None:
        (self.folder / "modo.txt").write_text(mode, encoding="utf-8")

    def calls(self) -> list[dict]:
        log = self.folder / "chamadas.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def received_docx(self, n: int = 1) -> Path:

        return self.folder / f"docx_{n}.docx"

    def pids(self) -> list[int]:
        text = (self.folder / "pids.txt").read_text(encoding="utf-8").split()
        return [int(x) for x in text]


@pytest.fixture
def fake_soffice(tmp_path) -> FakeSoffice:
    return FakeSoffice(tmp_path / "conversor de teste çé")


def process_alive(pid: int) -> bool:

    if os.name == "nt":
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            errors="replace",
        )
        return f'"{pid}"' in result.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def wait_until_gone(pids: list[int], seconds: float = 10.0) -> list[int]:

    deadline = time.time() + seconds
    alive = [p for p in pids if process_alive(p)]
    while alive and time.time() < deadline:
        time.sleep(0.2)
        alive = [p for p in alive if process_alive(p)]
    return alive




def pdf_fixture_generator():

    pytest.importorskip("pymupdf")
    sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
    import generate_pdf_fixture

    return generate_pdf_fixture


@pytest.fixture(scope="session")
def word_pdfs(tmp_path_factory) -> dict[str, Path]:

    generator = pdf_fixture_generator()
    if not generator.word_available():
        pytest.skip("Microsoft Word não encontrado")
    folder = tmp_path_factory.mktemp("pdf_do_word")
    pairs = {
        name: (generator.DOCX_DIR / f"{name}.docx", folder / f"{name}_word.pdf")
        for name in generator.PRODUCER_SOURCES
    }
    generator.word_to_pdf(list(pairs.values()))
    return {name: destination for name, (_, destination) in pairs.items()}


@pytest.fixture
def gui_app(tmp_path):

    tk = pytest.importorskip("tkinter")
    from exercise_formatter.gui import App, ImmediateRunner
    from exercise_formatter.gui_config import ConfigStore, ModelLibrary
    from exercise_formatter.gui_controller import Controller
    from exercise_formatter.gui_dialogs import ScriptedDialogs

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display para criar uma janela Tk")
    root.withdraw()
    controller = Controller(ConfigStore(tmp_path / "cfg"), ModelLibrary(tmp_path / "cfg" / "modelos"))
    opened: list[str] = []
    application = App(root, controller, ScriptedDialogs(), ImmediateRunner(), opener=opened.append, theme="claro")
    application.opened = opened
    yield application
    root.destroy()




def snapshot_fixtures(folder: Path) -> dict[str, tuple[int, int]]:

    return {
        str(path.relative_to(folder)): (path.stat().st_size, path.stat().st_mtime_ns)
        for path in folder.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }


def fixture_changes(before: dict, after: dict) -> list[str]:

    changes = [f"novo: {name}" for name in sorted(after.keys() - before.keys())]
    changes += [f"apagado: {name}" for name in sorted(before.keys() - after.keys())]
    changes += [f"alterado: {name}" for name in sorted(before.keys() & after.keys()) if before[name] != after[name]]
    return changes


@pytest.fixture(scope="session", autouse=True)
def fixtures_stay_untouched():

    folder = Path(__file__).parent / "fixtures"
    before = snapshot_fixtures(folder)
    yield
    changes = fixture_changes(before, snapshot_fixtures(folder))
    assert not changes, "a suíte mexeu na pasta de fixtures (use tmp_path para a saída): " + "; ".join(changes)
