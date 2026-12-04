"""``packaging/sandbox/roda.ps1`` (o teste físico no Windows Sandbox): o resumo não pode marcar FALHOU num autoteste que terminou com código 0 e a saída certa.

O defeito: no Windows PowerShell 5.1, ``[string](Get-Content arquivo_vazio -Raw)`` devolve ``$null`` (e não ``''``), e o ``.Trim()`` seguinte lançava "You cannot call a method on a null-valued expression". Os autotestes têm
stderr vazio, então os quatro passos caíam em ``FALHOU (excecao)`` com código 0 e a saída "OK" no log. O teste funcional roda o ``Run-Step`` do próprio script, extraído pelo parser do PowerShell, contra um executável de mentira."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "packaging" / "sandbox" / "roda.ps1"
POWERSHELL = shutil.which("powershell.exe")

needs_powershell = pytest.mark.skipif(os.name != "nt" or POWERSHELL is None, reason="precisa do Windows PowerShell")


def test_the_script_is_ascii_only_and_does_not_cast_get_content_to_string():
    text = SCRIPT.read_text(encoding="utf-8")

    assert all(ord(char) < 128 for char in text), "o script diz que não tem caractere fora do ASCII (o caminho com acento é montado com [char])"
    assert "[string](Get-Content" not in text, "esse idioma devolve $null para arquivo vazio no PowerShell 5.1"
    assert "function Read-Text" in text and "$stdout = Read-Text $out" in text and "$stderr = Read-Text $err" in text


def test_the_summary_lists_the_hash_the_extraction_and_the_four_self_tests_each_from_run_step():
    text = SCRIPT.read_text(encoding="utf-8")

    for key in ("'SHA-256 confere com SHA256SUMS.txt'", "'--self-test'", "'--self-test-pdf'", "'--gui-selftest (12 etapas)'", "'--licenses'"):
        assert f"$resumo[{key}]" in text, key
    for call in ("Run-Step '4a. --self-test'", "Run-Step '4b. --self-test-pdf'", "Run-Step '4c. --gui-selftest'", "Run-Step '4d. --licenses'"):
        assert call in text, call


def run_step(tmp_path: Path, argument: str, ok_text: str) -> tuple[str, str]:

    log = tmp_path / "resultado.txt"
    command = f"""
$ErrorActionPreference = 'Stop'
$ast = [System.Management.Automation.Language.Parser]::ParseFile('{SCRIPT}', [ref]$null, [ref]$null)
$wanted = 'Log', 'Section', 'Read-Text', 'Run-Step'
foreach ($f in $ast.FindAll({{ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }}, $true)) {{
    if ($wanted -contains $f.Name) {{ Invoke-Expression $f.Extent.Text }}
}}
$log = '{log}'
$saida = '{tmp_path}'
$exe = '{POWERSHELL}'
$result = Run-Step 'teste' @('-NoProfile', '-Command', '{argument}') '{ok_text}' 60
'RESULT=' + $result
"""
    done = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
    lines = [line for line in done.stdout.splitlines() if line.startswith("RESULT=")]
    assert lines, f"o PowerShell não devolveu o resultado: {done.stdout!r} {done.stderr!r}"
    return lines[-1].removeprefix("RESULT=").strip(), log.read_text(encoding="utf-8-sig")


@needs_powershell
def test_a_self_test_with_code_0_empty_stderr_and_the_right_output_is_ok(tmp_path):
    result, log = run_step(tmp_path, "Write-Output ''self-test OK: 3 exercicio(s)''", "self-test OK")

    assert result == "OK"
    assert "Codigo de retorno: 0" in log and "ERRO ao executar" not in log


@needs_powershell
def test_a_wrong_output_or_a_failing_code_is_still_a_failure(tmp_path):
    result, log = run_step(tmp_path, "Write-Output ''outra coisa''", "self-test OK")
    assert result == "FALHOU (codigo 0)"

    result, _ = run_step(tmp_path, "Write-Output ''self-test OK''; exit 3", "self-test OK")
    assert result == "FALHOU (codigo 3)"


@needs_powershell
def test_the_read_text_helper_returns_empty_for_a_missing_or_empty_file(tmp_path):
    empty, filled = tmp_path / "vazio.txt", tmp_path / "cheio.txt"
    empty.write_bytes(b"")
    filled.write_text("linha\n", encoding="utf-8")
    command = f"""
$ast = [System.Management.Automation.Language.Parser]::ParseFile('{SCRIPT}', [ref]$null, [ref]$null)
$f = $ast.FindAll({{ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Read-Text' }}, $true)[0]
Invoke-Expression $f.Extent.Text
'VAZIO=[' + (Read-Text '{empty}').Trim() + ']'
'AUSENTE=[' + (Read-Text '{tmp_path / "nao_existe.txt"}').Trim() + ']'
'CHEIO=[' + (Read-Text '{filled}').Trim() + ']'
"""
    done = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)

    assert "VAZIO=[]" in done.stdout and "AUSENTE=[]" in done.stdout and "CHEIO=[linha]" in done.stdout, (done.stdout, done.stderr)
