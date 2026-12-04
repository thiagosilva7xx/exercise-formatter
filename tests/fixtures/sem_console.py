"""Roda DENTRO de um processo sem console (``pythonw.exe`` lançado sem terminal), como a janela do Provarq no .exe: ``sys.stdout``, ``sys.stderr`` e ``sys.stdin`` são ``None`` e os handles padrão do
Windows são inválidos. Uso: ``pythonw sem_console.py MODO ARQUIVO_DE_SAIDA.json``.

Modos: ``backend`` (o ``LlamaServerBackend`` inicia o servidor falso, pergunta e encerra) e ``herdado`` (o controle: um ``Popen`` comum, sem redirecionar os canais, que é o que o teste da 7A fazia).
O resultado vai como JSON no arquivo (não há onde imprimir)."""

import json
import subprocess
import sys
import traceback
from pathlib import Path

modo, saida = sys.argv[1], Path(sys.argv[2])
resultado = {"modo": modo, "stdout_none": sys.stdout is None, "stderr_none": sys.stderr is None, "stdin_none": sys.stdin is None, "ok": False}
try:
    if modo == "backend":
        sys.path.insert(0, str(Path(sys.argv[3]) / "src"))
        from exercise_formatter.pipeline.llm import LlamaServerBackend, LlamaServerConfig

        fake = str(Path(sys.argv[3]) / "tests" / "fixtures" / "fake_llama_server.py")
        config = LlamaServerConfig("", "", timeout=30, timeout_inicio=60, comando=(sys.executable, "-u", fake, "--modo", "ok", "--rotulo", "header"))
        with LlamaServerBackend(config) as backend:
            resultado["resposta"] = backend.gerar_restrito("P", opcoes=["header", "cover"])
            processo = backend._processo
            resultado["filho_vivo"] = processo.poll() is None
        resultado["filho_encerrado"] = processo.poll() is not None
        resultado["ok"] = resultado["resposta"] == "header" and resultado["filho_vivo"] and resultado["filho_encerrado"]
    else:
        subprocess.Popen([sys.executable, "-c", "pass"]).wait()
        resultado["ok"] = True
except BaseException as error:  # noqa: BLE001
    resultado["erro"] = f"{type(error).__name__}: {error}"
    resultado["traceback"] = traceback.format_exc()[-600:]
saida.write_text(json.dumps(resultado, ensure_ascii=False), encoding="utf-8")
