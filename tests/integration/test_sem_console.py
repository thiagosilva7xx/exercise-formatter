"""O backend do assistente num processo SEM console (como a janela do Provarq no .exe, que roda com ``pythonw``): o servidor é iniciado com os três canais em DEVNULL e sem janela de console, pergunta e encerra.

O cenário é o de um .exe aberto por duplo clique: sem console e com os handles padrão NULOS (``sys.stdout``, ``sys.stderr`` e ``sys.stdin`` são ``None``). Observação: nesse cenário um ``Popen`` comum, sem redirecionar, também funciona;
o ``WinError 6`` da falha do teste da 7A vinha de handles **inválidos e não nulos** herdados (o pytest capturando a saída). O backend não herda nenhum canal (DEVNULL nos três) e vale nos dois casos."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tests" / "fixtures" / "sem_console.py"
PYTHONW = Path(sys.executable).with_name("pythonw.exe")

pytestmark = pytest.mark.skipif(os.name != "nt" or not PYTHONW.is_file(), reason="precisa do pythonw.exe do Windows")

DETACHED_PROCESS = 0x00000008
CREATE_NO_WINDOW = 0x08000000


def run_without_console(mode: str, tmp_path: Path, timeout: float = 90.0) -> dict:
    out = tmp_path / f"{mode}.json"
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESTDHANDLES
    process = subprocess.Popen(
        [str(PYTHONW), str(SCRIPT), mode, str(out), str(ROOT)], startupinfo=startup, creationflags=DETACHED_PROCESS | CREATE_NO_WINDOW, close_fds=False,
    )
    deadline = time.monotonic() + timeout
    while not out.exists() and time.monotonic() < deadline and process.poll() is None:
        time.sleep(0.2)
    process.wait(timeout=30)
    assert out.exists(), "o processo sem console terminou sem escrever o resultado"
    return json.loads(out.read_text(encoding="utf-8"))


def test_the_backend_starts_asks_and_ends_the_server_in_a_process_without_console(tmp_path):
    result = run_without_console("backend", tmp_path)

    assert result["stdout_none"] and result["stderr_none"], "o cenário não é de um processo sem console"
    assert result.get("erro") is None, result.get("traceback")
    assert result["ok"] and result["resposta"] == "header" and result["filho_vivo"] and result["filho_encerrado"]
